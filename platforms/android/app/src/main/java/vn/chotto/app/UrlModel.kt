package vn.chotto.app

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import kotlin.math.exp
import kotlin.math.ln
import org.json.JSONObject

/**
 * Model Tầng 2.5 (LightGBM + char-CNN int8) chạy bằng Kotlin thuần, cùng phép tính với `chotto/ml/npmodel.py`.
 * File `assets/ml/chotto_url_model.bin` do `tools/export_android_ml.py` sinh (định dạng mô tả ở đó).
 */
class UrlModel private constructor(
    private val trees: Trees,
    private val cnn: Cnn,
    private val w: Double,
    private val charMaxLen: Int,
    val fpr01: Double,
    val fpr001: Double,
) {
    private class Trees(
        val feature: IntArray, val threshold: FloatArray, val yes: IntArray, val no: IntArray, val flags: ByteArray,
        val value: DoubleArray, val roots: IntArray, val base: Double,
    )

    private class Conv(
        val k: Int, val padL: Int, val padR: Int, val outCh: Int, val scale: Float, val zero: Int,
        val w: ByteArray, val bias: FloatArray,
    )

    private class Dense(val rows: Int, val cols: Int, val scale: Float, val zero: Int, val w: ByteArray, val bias: FloatArray)

    private class Cnn(
        val embScale: Float, val embZero: Int, val dim: Int, val emb: ByteArray,
        val convs: List<Conv>, val fc1: Dense, val fc2: Dense,
    )

    fun pTrees(url: String): Double {
        val features = MlFeatures.extract(url)
        val x = FloatArray(features.size) { features[it].toFloat() }
        var sum = 0.0
        for (root in trees.roots) {
            var node = root
            var steps = 0
            while (trees.flags[node].toInt() and 1 == 0) {
                val v = x[trees.feature[node]]
                val yes = v <= trees.threshold[node] || (v.isNaN() && trees.flags[node].toInt() and 2 != 0)
                node = if (yes) trees.yes[node] else trees.no[node]
                check(++steps < 4096) { "cây không kết thúc" }
            }
            sum += trees.value[node]
        }
        return sigmoid(trees.base + sum)
    }

    fun zCnn(url: String): Double {
        val ids = MlFeatures.charEncode(url, charMaxLen)
        val length = ids.size
        val dim = cnn.dim
        // x[kênh][thời gian] đã trừ zero point (đệm = 0 = đúng zero point).
        val x = Array(dim) { c -> IntArray(length) { t -> (cnn.emb[ids[t] * dim + c].toInt() and 0xFF) - cnn.embZero } }
        val valid = maxOf(ids.count { it > 0 }, 1).toFloat()
        var total = 0
        for (conv in cnn.convs) total += 2 * conv.outCh
        val pooled = FloatArray(total)
        var offset = 0
        val acc = IntArray(length)
        for (conv in cnn.convs) {
            val scale = cnn.embScale * conv.scale
            val outputs = minOf(length + conv.padL + conv.padR - conv.k + 1, length)
            val maxes = FloatArray(conv.outCh)
            val means = FloatArray(conv.outCh)
            for (o in 0 until conv.outCh) {
                acc.fill(0)
                for (c in 0 until dim) {
                    val row = x[c]
                    for (k in 0 until conv.k) {
                        val weight = conv.w[(o * dim + c) * conv.k + k] - conv.zero
                        if (weight == 0) continue
                        val shift = k - conv.padL
                        val end = minOf(outputs, length - shift)
                        var t = maxOf(0, -shift)
                        while (t < end) { acc[t] += row[t + shift] * weight; t++ }
                    }
                }
                var max = Float.NEGATIVE_INFINITY
                var sum = 0.0
                for (t in 0 until outputs) {
                    var v = maxOf(acc[t].toFloat() * scale + conv.bias[o], 0f)
                    if (ids[t] == 0) v = 0f
                    if (v > max) max = v
                    sum += v
                }
                maxes[o] = max
                means[o] = sum.toFloat() / valid
            }
            maxes.copyInto(pooled, offset); offset += conv.outCh
            means.copyInto(pooled, offset); offset += conv.outCh
        }
        val hidden = dense(pooled, cnn.fc1)
        for (i in hidden.indices) hidden[i] = maxOf(hidden[i], 0f)
        return dense(hidden, cnn.fc2)[0].toDouble()
    }

    /** `DynamicQuantizeLinear` + `MatMulInteger` + giải lượng tử của ONNX. */
    private fun dense(input: FloatArray, d: Dense): FloatArray {
        check(input.size == d.rows)
        var lo = 0f
        var hi = 0f
        for (v in input) { if (v < lo) lo = v; if (v > hi) hi = v }
        val scale = (hi - lo) / 255f
        val zero = if (scale == 0f) 0 else Math.rint((0f - lo / scale).toDouble()).toInt().coerceIn(0, 255)
        val q = IntArray(input.size) {
            if (scale == 0f) 0 else (Math.rint((input[it] / scale).toDouble()) + zero).toInt().coerceIn(0, 255) - zero
        }
        val acc = IntArray(d.cols)
        for (r in 0 until d.rows) {
            val a = q[r]
            if (a == 0) continue
            for (c in 0 until d.cols) acc[c] += a * (d.w[r * d.cols + c] - d.zero)
        }
        val s = scale * d.scale
        return FloatArray(d.cols) { acc[it].toFloat() * s + d.bias[it] }
    }

    /** Xác suất lừa đảo 0..1 của chuỗi URL. */
    fun score(url: String): Double {
        val p = pTrees(url).coerceIn(CLIP, 1.0 - CLIP)
        return sigmoid(w * ln(p / (1.0 - p)) + (1.0 - w) * zCnn(url))
    }

    companion object {
        private const val CLIP = 1e-6

        private fun sigmoid(z: Double): Double = if (z >= 0) 1.0 / (1.0 + exp(-z)) else exp(z).let { it / (1.0 + it) }

        /** Nạp model; file hỏng, sai sha256 hoặc lệch phiên bản feature thì ném lỗi (người gọi bỏ qua Tầng 2.5). */
        fun load(metaJson: String, blob: ByteArray): UrlModel {
            val meta = JSONObject(metaJson)
            require(meta.getInt("feature_version") == MlLists.FEATURE_VERSION) { "lệch phiên bản feature" }
            require(meta.getInt("char_version") == MlLists.CHAR_VERSION) { "lệch cách mã hóa ký tự" }
            val sha = MessageDigest.getInstance("SHA-256").digest(blob).joinToString("") { "%02x".format(it) }
            require(sha == meta.getString("sha256")) { "sha256 của model không khớp" }
            val b = ByteBuffer.wrap(blob).order(ByteOrder.LITTLE_ENDIAN)
            fun bytes(n: Int) = ByteArray(n).also { b.get(it) }
            fun ints(n: Int) = IntArray(n).also { b.asIntBuffer().get(it); b.position(b.position() + n * 4) }
            fun floats(n: Int) = FloatArray(n).also { b.asFloatBuffer().get(it); b.position(b.position() + n * 4) }
            fun doubles(n: Int) = DoubleArray(n).also { b.asDoubleBuffer().get(it); b.position(b.position() + n * 8) }
            require(String(bytes(4), Charsets.US_ASCII) == "CHML" && b.int == 1) { "không phải file model" }
            val n = b.int
            val feature = ints(n)
            val threshold = floats(n)
            val yes = ints(n)
            val no = ints(n)
            val flags = bytes(n)
            val value = doubles(n)
            val roots = ints(b.int)
            val trees = Trees(feature, threshold, yes, no, flags, value, roots, b.double)
            val embScale = b.float
            val embZero = b.int
            val vocab = b.int
            val dim = b.int
            val emb = bytes(vocab * dim)
            val convs = List(b.int) {
                val k = b.int
                val padL = b.int
                val padR = b.int
                val outCh = b.int
                val scale = b.float
                val zero = b.int
                Conv(k, padL, padR, outCh, scale, zero, bytes(outCh * dim * k), floats(outCh))
            }
            fun readDense(): Dense {
                val rows = b.int
                val cols = b.int
                val scale = b.float
                val zero = b.int
                return Dense(rows, cols, scale, zero, bytes(rows * cols), floats(cols))
            }
            val cnn = Cnn(embScale, embZero, dim, emb, convs, readDense(), readDense())
            require(!b.hasRemaining()) { "file model thừa dữ liệu" }
            val cuts = meta.getJSONObject("thresholds")
            return UrlModel(
                trees, cnn, meta.getDouble("w"), meta.getInt("char_maxlen"),
                cuts.getDouble("fpr_0.01"), cuts.getDouble("fpr_0.001"),
            )
        }
    }
}
