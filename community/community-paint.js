// Registered to the same crown groups and record IDs as the orbitable model.
// Unit icosphere (subdivided once: 42 vertices, 80 triangles) shared as the base for every
// 3D foliage mass so each crown cluster has real volume from every orbit angle.
const canopyBaseSphere = (() => {
  const norm = (v) => {
    const l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / l, v[1] / l, v[2] / l];
  };
  const phi = (1 + Math.sqrt(5)) / 2;
  const raw = [
    [-1,phi,0],[1,phi,0],[-1,-phi,0],[1,-phi,0],
    [0,-1,phi],[0,1,phi],[0,-1,-phi],[0,1,-phi],
    [phi,0,-1],[phi,0,1],[-phi,0,-1],[-phi,0,1]
  ].map(norm);
  let tris = [
    [0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],
    [1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],
    [3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],
    [4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]
  ];
  const verts = raw.slice();
  const midCache = new Map();
  const mid = (a, b) => {
    const key = a < b ? a + "," + b : b + "," + a;
    if (midCache.has(key)) return midCache.get(key);
    const idx = verts.length;
    verts.push(norm([
      (verts[a][0] + verts[b][0]) * .5,
      (verts[a][1] + verts[b][1]) * .5,
      (verts[a][2] + verts[b][2]) * .5
    ]));
    midCache.set(key, idx);
    return idx;
  };
  const next = [];
  for (const [a, b, c] of tris) {
    const ab = mid(a, b), bc = mid(b, c), ca = mid(c, a);
    next.push([a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]);
  }
  return { verts, tris: next };
})();

class PaintedTree {
  // count leaves are split evenly over the leaf masses, in number order.
  constructor(wood, foliage, groups, count, woodFaces, ground) {
    this.wood = wood;
    this.faces = woodFaces.map(face=>({...face,exposed:exposedBark(face.points)}))
      .filter(face=>face.exposed.length>=3);
    this.ground = ground;
    this.patterns = [];
    this.accents = [];
    this.accentPoints = new Map();
    this.leafArt = document.getElementById("leaf-art");
    this.foliage = foliage;
    this.perLayer = Math.ceil(count/groups.length);
    this.layers = groups.map(([x,y,z,r],i) => ({
      x, y, z, r, index:i, width:r*3.05, height:r*1.85, flip:i%3 === 0 ? -1 : 1,
      rotation:.10*Math.sin(i*1.7), start:i*this.perLayer+1,
      count:Math.max(0,Math.min(this.perLayer,count-i*this.perLayer))
    }));
    this.buildCanopy3D();
  }

  // Organic 3D lobe displacement for a point on a crown cluster.
  lobeScale(wx, wy, wz, phase, dy) {
    const broad = .15*Math.sin(wx*.022 + wz*.019 + phase)*Math.cos(wy*.027 - phase*.7);
    const detail = .085*Math.sin(wx*.049 - wy*.043 + wz*.038 + phase*1.3);
    const flatBase = dy < 0 ? 1 + dy*.18 : 1;
    return (1 + broad + detail)*flatBase;
  }

  // Build true 3D cel-shaded foliage volumes + fixed 3D rim leaf fronds + 300 3D leaf
  // attachment points per cluster. Nothing billboards toward the camera.
  buildCanopy3D() {
    const n = this.layers.length || 1;
    let cx = 0, cy = 0, cz = 0;
    for (const l of this.layers) { cx += l.x; cy += l.y; cz += l.z; }
    cx /= n; cy /= n; cz /= n;
    let minY = Infinity, maxY = -Infinity, maxDist = 1;
    for (const l of this.layers) {
      if (l.y - l.r < minY) minY = l.y - l.r;
      if (l.y + l.r > maxY) maxY = l.y + l.r;
      const d = Math.hypot(l.x - cx, l.y - cy, l.z - cz) + l.r;
      if (d > maxDist) maxDist = d;
    }
    this.canopyTris = [];
    this.canopyFronds = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));

    const makeCard = (anchor, uAxis, vAxis, w, h, shadeNormal, meta, flip) => {
      const right = uAxis.map(v => v * w * .5);
      const up = vAxis.map(v => v * h * .5);
      const corners = [
        [anchor[0] - right[0] - up[0], anchor[1] - right[1] - up[1], anchor[2] - right[2] - up[2]],
        [anchor[0] + right[0] - up[0], anchor[1] + right[1] - up[1], anchor[2] + right[2] - up[2]],
        [anchor[0] + right[0] + up[0], anchor[1] + right[1] + up[1], anchor[2] + right[2] + up[2]],
        [anchor[0] - right[0] + up[0], anchor[1] - right[1] + up[1], anchor[2] - right[2] + up[2]]
      ];
      const planeNormal = unit(cross(uAxis, vAxis));
      this.canopyFronds.push({ points: corners, normal: shadeNormal, planeNormal, meta, flip });
    };

    for (const layer of this.layers) {
      const { x, y, z, r, index } = layer;
      const phase = index * 2.39996;
      const rx = r * (1.22 + .10 * Math.sin(phase * 1.7));
      const ry = r * (.68 + .07 * Math.cos(phase * 1.3));
      const rz = r * (1.22 + .10 * Math.cos(phase * 2.1));
      const variation = .5 + .5 * Math.sin(index * 4.17);

      // Pure 3D layered leaf clusters (no solid polygonal core):
      // inner darker clusters give lush volume, middle & outer clusters create airy anime fluff.
      const tiers = [
        { count: 10, scale: .56, aoBase: .22, sizeMult: .96, dyMin: -.60, dyMax: .82 },
        { count: 14, scale: .88, aoBase: .42, sizeMult: .88, dyMin: -.52, dyMax: .92 },
        { count: 12, scale: 1.12, aoBase: .60, sizeMult: .76, dyMin: -.35, dyMax: .96 }
      ];

      tiers.forEach((tier, tIdx) => {
        for (let f = 0; f < tier.count; f++) {
          const u = (f + .5) / tier.count;
          const dy = tier.dyMax - u * (tier.dyMax - tier.dyMin);
          const ring = Math.sqrt(Math.max(0, 1 - dy * dy));
          const theta = (f + tIdx * 7) * goldenAngle + phase * (1.7 + tIdx * .4);
          const dx = Math.cos(theta) * ring, dz = Math.sin(theta) * ring;
          const bx = x + dx * rx, by = y + dy * ry, bz = z + dz * rz;
          const s = this.lobeScale(bx, by, bz, phase, dy) * tier.scale;
          const anchor = [x + dx * rx * s, y + dy * ry * s, z + dz * rz * s];
          const out = unit([dx / rx, dy / ry, dz / rz]);
          const crownOut = unit([anchor[0] - cx, (anchor[1] - (cy - 140)) * 1.15 + 90, anchor[2] - cz]);
          const shadeNormal = unit(lerp(out, crownOut, .62));
          const distNorm = Math.min(1, Math.hypot(anchor[0] - cx, (anchor[1] - cy) * 1.1, anchor[2] - cz) / maxDist);
          const crownH = Math.max(0, Math.min(1, (anchor[1] - minY) / Math.max(1, maxY - minY)));
          const ao = Math.max(.18, Math.min(1, tier.aoBase + .25 * (dy * .5 + .5) + .22 * distNorm));
          const meta = [ao, crownH, variation, 1];

          const upRef = Math.abs(out[1]) > .88 ? [1, 0, 0] : [0, 1, 0];
          const t1 = unit(cross(upRef, out));
          const t2 = unit(cross(out, t1));
          const spin = (f * 1.37 + phase + tIdx * 1.1) % (Math.PI * 2);
          const cs = Math.cos(spin), sn = Math.sin(spin);
          const uAxis = [t1[0]*cs + t2[0]*sn, t1[1]*cs + t2[1]*sn, t1[2]*cs + t2[2]*sn];
          const vAxis = [-t1[0]*sn + t2[0]*cs, -t1[1]*sn + t2[1]*cs, -t1[2]*sn + t2[2]*cs];
          const size = r * tier.sizeMult * (.92 + .18 * Math.sin(f * 3.1 + phase));

          // Three fixed crossed world-space planes per cluster (tri-star 60°/90°) so every
          // viewing angle always sees full, crisp 3D leaves without ever collapsing flat.
          const vA = unit([vAxis[0]*.86 + out[0]*.51, vAxis[1]*.86 + out[1]*.51, vAxis[2]*.86 + out[2]*.51]);
          makeCard(anchor, uAxis, vA, size * 1.15, size * 1.05, shadeNormal, meta, f % 2 ? 1 : -1);

          const uB = unit([uAxis[0]*.5 + vAxis[0]*.866, uAxis[1]*.5 + vAxis[1]*.866, uAxis[2]*.5 + vAxis[2]*.866]);
          const vB = unit([-uAxis[0]*.43 + vAxis[0]*.25 + out[0]*.866, -uAxis[1]*.43 + vAxis[1]*.25 + out[1]*.866, -uAxis[2]*.43 + vAxis[2]*.25 + out[2]*.866]);
          makeCard(anchor, uB, vB, size * 1.05, size * .98, shadeNormal, meta, f % 2 ? -1 : 1);

          if (tIdx < 2 || f % 2 === 0) {
            const uC = unit([uAxis[0]*-.5 + vAxis[0]*.866, uAxis[1]*-.5 + vAxis[1]*.866, uAxis[2]*-.5 + vAxis[2]*.866]);
            const vC = unit([uAxis[0]*.43 + vAxis[0]*.25 + out[0]*.866, uAxis[1]*.43 + vAxis[1]*.25 + out[1]*.866, uAxis[2]*.43 + vAxis[2]*.25 + out[2]*.866]);
            makeCard(anchor, uC, vC, size, size * .95, shadeNormal, meta, 1);
          }
        }
      });

      // 300 fixed 3D surface hit points for community leaves on this cluster.
      layer.samples3D = Array.from({ length: 300 }, (_, sIdx) => {
        const t = (sIdx + .5) / 300;
        const dy = 1 - 2 * t;
        const ring = Math.sqrt(Math.max(0, 1 - dy * dy));
        const theta = sIdx * goldenAngle + phase;
        const dx = Math.cos(theta) * ring, dz = Math.sin(theta) * ring;
        const bx = x + dx * rx, by = y + dy * ry, bz = z + dz * rz;
        const sc = this.lobeScale(bx, by, bz, phase, dy) * 1.06;
        const out = unit([dx / rx, dy / ry, dz / rz]);
        return {
          ox: dx * rx * sc, oy: dy * ry * sc, oz: dz * rz * sc,
          nx: out[0], ny: out[1], nz: out[2]
        };
      });
    }
  }

  // Each leaf sits on one of the 300 3D surface points of its mass. Thousands of leaves
  // share a mass, so about ten share each point; the first record stands for them.
  sampleOf(layer,j) {
    return (j*137+layer.index*19)%300;
  }

  place(leaf) {
    const layer = this.layers[Math.floor((leaf.id-1)/this.perLayer)];
    const sample = this.sampleOf(layer,leaf.id-layer.start);
    const pt = layer.samples3D[sample];
    leaf.paint = {
      layer, sample,
      u: paintedLeafSamples[sample*2]/255,
      v: paintedLeafSamples[sample*2+1]/255,
      ox: pt.ox, oy: pt.oy, oz: pt.oz,
      nx: pt.nx, ny: pt.ny, nz: pt.nz
    };
  }

  // Leaf numbers on one hit point: j ≡ (s-19i)·137⁻¹ (mod 300), and 137⁻¹ = 173.
  firstLeafAtSample(layer,sample) {
    const first = ((((sample-layer.index*19)%300)+300)%300*173)%300;
    return first < layer.count ? layer.start+first : 0;
  }

  get ready() {
    return this.wood.complete && this.wood.naturalWidth;
  }

  leafPoint(leaf,view,t=0) {
    const { layer, ox, oy, oz } = leaf.paint;
    const sway = t ? 16*(Math.sin(t*10+leaf.id)-Math.sin(leaf.id)) : 0;
    const wx = layer.x + ox + t*46 + sway;
    const wy = (layer.y + oy) * (1 - t*t);
    const wz = layer.z + oz + t*30;
    return project([wx, wy, wz]);
  }

  prepareAccents(entries) {
    // Use the front records in each small patch so rear leaves don't shine through the crown.
    const depthAt=new Map(), cell=Math.max(9,18*view.scale);
    const key=p=>Math.floor(p.x/cell)+","+Math.floor(p.y/cell);
    for (const {point} of entries) {
      const k=key(point);
      depthAt.set(k,Math.max(depthAt.get(k)??-Infinity,point.depth));
    }
    this.accents=entries.filter(({point})=>depthAt.get(key(point))-point.depth<24);
  }

  drawAccents(ctx,seconds,animate) {
    this.accentPoints.clear();
    const art=this.leafArt;
    if (!art.naturalWidth) return;
    const aspect=art.naturalHeight/art.naturalWidth;
    for (const {leaf,point} of this.accents) {
      const phase=leaf.paint.layer.x*.012+leaf.paint.u*1.3;
      const gust=animate ? Math.sin(seconds*1.65+phase)*.72+Math.sin(seconds*3.1+phase)*.28 : 0;
      const length=(leaf.size*1.8+3)*point.factor;
      const x=point.x+canopyOffset(point.y)+gust*length*.15, y=point.y+gust*length*.055;
      this.accentPoints.set(leaf.id,{...point,x,y});
      ctx.save();
      ctx.translate(x,y);
      ctx.rotate(leaf.angle+gust*.22);
      ctx.scale(leaf.id%2 ? 1 : -1,1);
      const height=length*aspect*(.83+.15*gust);
      ctx.fillStyle="#16271966";
      ctx.beginPath();
      ctx.ellipse(length*.04,height*.25,length*.47,height*.36,0,0,2*Math.PI);
      ctx.fill();
      ctx.globalAlpha=.84;
      ctx.drawImage(art,-length*.5,-height*.5,length,height);
      ctx.restore();
    }
    if (!animate) return;
    // Short ink strokes follow a passing gust; leave quiet beats between gusts.
    const t=(seconds%7)/2.4;
    if (t>=1) return;
    const p=project([-640+1280*t,1000+30*Math.sin(t*Math.PI),220]);
    ctx.save();
    ctx.strokeStyle="#f6f1ca";
    ctx.globalAlpha=.42*Math.sin(t*Math.PI);
    ctx.lineWidth=Math.max(.7,view.scale*.9);
    ctx.lineCap="round";
    for (let i=0;i<2;i++) {
      const x=p.x+i*17*p.factor,y=p.y+i*7*p.factor;
      ctx.beginPath(); ctx.moveTo(x,y);
      ctx.quadraticCurveTo(x+21*p.factor,y-7*p.factor,x+(45-i*16)*p.factor,y-5*p.factor);
      ctx.stroke();
    }
    ctx.restore();
  }

  prepareBark(ctx) {
    for (let level=0;level<12;level++) {
      const tile=document.createElement("canvas");
      tile.width=this.wood.naturalWidth;
      tile.height=this.wood.naturalHeight;
      const brush=tile.getContext("2d");
      brush.drawImage(this.wood,0,0);
      brush.fillStyle=level<8 ? "#122026" : "#f2e1a5";
      brush.globalAlpha=level<8 ? (8-level)*.087 : (level-8)*.055;
      brush.fillRect(0,0,tile.width,tile.height);
      this.patterns.push(ctx.createPattern(tile,"repeat"));
    }
  }

  drawBark(ctx,face,points) {
    const lit=dot(face.normal,light);
    const pattern=this.patterns[Math.max(0,Math.min(11,Math.round(5.8+lit*5.2)))];
    const [u0,v0,u1,v1]=face.barkUV;
    const w=this.wood.naturalWidth,h=this.wood.naturalHeight;
    const du=(u1-u0)*w,dv=(v1-v0)*h;
    // Map each triangle of the tapered quad to the same continuous strip of painted grain.
    const triangle=(origin,along,up,u,v,sign)=>{
      const a=(along.x-origin.x)/(du*sign), b=(along.y-origin.y)/(du*sign);
      const c=(up.x-origin.x)/(dv*sign), d=(up.y-origin.y)/(dv*sign);
      if (Math.abs(a*d-b*c)<1e-8) return;
      pattern.setTransform({a,b,c,d,e:origin.x-a*u*w-c*v*h,f:origin.y-b*u*w-d*v*h});
      ctx.fillStyle=ctx.strokeStyle=pattern;
      ctx.beginPath();
      ctx.moveTo(origin.x,origin.y);
      ctx.lineTo(along.x,along.y);
      ctx.lineTo(up.x,up.y);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    };
    triangle(points[0],points[1],points[3],u0,v0,1);
    triangle(points[2],points[3],points[1],u1,v1,-1);
  }

  // Painter's order shared by the WebGL and Canvas 2D renderers.
  sorted(view,eye) {
    const items=[];
    for (const piece of this.ground) {
      const points=piece.vertices.map(project);
      items.push({piece,points,depth:points.reduce((sum,p)=>sum+p.depth,0)/points.length});
    }
    for (const face of this.faces) {
      if (dot(face.normal,eye)<-.08) continue;
      const points=face.points.map(project);
      const depth=points.reduce((sum,p)=>sum+p.depth,0)/4;
      items.push({face,points,depth});
    }
    for (const layer of this.layers) {
      if (!layer.count) continue;
      const point=project([layer.x,layer.y,layer.z]);
      // Leaves cover the twigs inside the crown, including on its far side.
      items.push({layer,point,depth:point.depth+layer.width*.22});
    }
    items.sort((a,b)=>a.depth-b.depth);
    return { items,visible:[] };
  }

  // Drawing only records which leaf masses are on screen; hit targets are built from them
  // on demand, because a turn of the view would otherwise rebuild tens of thousands.
  addVisible(layer,point,view,visible) {
    visible.push({layer,point});
  }

  // One live leaf per 3D surface point on the front side of each visible mass;
  // every 97th point only for the leaves that flutter in the wind.
  targets(shown,view,fluttering=false) {
    const entries=[];
    const eye=[view.sinYaw*view.cosPitch,view.sinPitch,view.cosYaw*view.cosPitch];
    for (const {layer} of shown) {
      for (let sample=0;sample<300;sample+=fluttering ? 97 : 1) {
        const pt=layer.samples3D[sample];
        if (pt.nx*eye[0]+pt.ny*eye[1]+pt.nz*eye[2]<-.1) continue;
        const id=this.firstLeafAtSample(layer,sample);
        if (!id) continue;
        const leaf=leafAt(id);
        entries.push({leaf,point:this.leafPoint(leaf,view,0)});
      }
    }
    return entries;
  }

  draw(ctx,view) {
    const drawn=treeGL?.draw(this,view,ctx);
    if (drawn) return drawn;
    if (!this.patterns.length) this.prepareBark(ctx);
    const eye=[view.sinYaw*view.cosPitch,view.sinPitch,view.cosYaw*view.cosPitch];
    const items=[];
    for (const piece of this.ground) {
      const points=piece.vertices.map(project);
      items.push({piece,points,depth:points.reduce((sum,p)=>sum+p.depth,0)/points.length});
    }
    for (const face of this.faces) {
      if (dot(face.normal,eye)<-.08) continue;
      const points=face.points.map(project);
      items.push({face,points,depth:points.reduce((sum,p)=>sum+p.depth,0)/4});
    }
    const foliagePalette=["#233b32","#335340","#4f7245","#799648","#b8c159"];
    for (const frondItem of this.canopyFronds) {
      if (Math.abs(dot(frondItem.planeNormal,eye))<.2) continue;
      const points=frondItem.points.map(project);
      const tone=Math.max(0,Math.min(4,Math.floor((dot(frondItem.normal,light)*.5+.5)*frondItem.meta[0]*5)));
      items.push({canopy:foliagePalette[tone],points,depth:points.reduce((sum,p)=>sum+p.depth,0)/4});
    }
    items.sort((a,b)=>a.depth-b.depth);
    const visible=[];
    for (const layer of this.layers) {
      if (!layer.count) continue;
      this.addVisible(layer,project([layer.x,layer.y,layer.z]),view,visible);
    }
    ctx.lineWidth=.55;
    ctx.lineJoin="round";
    for (const item of items) {
      if (item.canopy) {
        polygon(item.points,item.canopy,ctx);
        continue;
      }
      if (item.piece) {
        const piece=item.piece;
        if(piece.sprite) {
          const p=item.points[0];
          const span=piece.width*p.factor;
          const width=span*(.62+.38*Math.abs(Math.cos(piece.angle-view.yaw)));
          ctx.drawImage(piece.sprite,p.x-width/2,p.y-span*.15,width,span*.195);
        } else {
          polygon(item.points,piece.color,ctx);
        }
        continue;
      }
      if (item.face) {
        const {face,points}=item;
        const clipped=face.exposed!==face.points;
        if (clipped) {
          ctx.save();
          tracePolygon(face.exposed.map(project),ctx);
          ctx.clip();
        }
        this.drawBark(ctx,face,points);
        if (face.edges) {
          ctx.save();
          ctx.globalAlpha=.42;
          inkFace({...face,points},eye,ctx);
          ctx.restore();
        }
        if (face.points.some(p=>p[1]<15)) {
          const [x,,z]=lerp(face.points[0],face.points[2],.5);
          const y=groundHeight(x,z);
          const base=project([x,y,z]),top=project([x,y+15,z]);
          const stain=ctx.createLinearGradient(base.x,base.y,top.x,top.y);
          stain.addColorStop(0,"#39362db8");
          stain.addColorStop(.45,"#60554059");
          stain.addColorStop(1,"#60554000");
          polygon(points,stain,ctx);
        }
        if (clipped) ctx.restore();
        continue;
      }
    }
    return visible;
  }
}
