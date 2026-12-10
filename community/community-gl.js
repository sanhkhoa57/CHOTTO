// WebGL2 renderer for the 3D tree: cel-shaded bark, true 3D cel-shaded foliage volumes,
// fixed 3D oak leaf fronds, and hardware depth testing so limbs and crown masses interleave
// cleanly at every orbit angle. Canvas 2D stays as the fallback.
const treeGL = (() => {
  const surface = document.createElement("canvas");
  const gl = surface.getContext("webgl2", { antialias:true, premultipliedAlpha:true, depth:true });
  if (!gl) return null;
  const vertexSource = `#version 300 es
    in vec3 position; in vec2 uv; in vec4 color; in vec3 world; in vec2 mode; in vec3 normal;
    uniform vec2 size;
    uniform float windTime, windScale;
    out vec2 vUv; out vec4 vColor; out vec3 vWorld; flat out vec2 vMode; out vec3 vNormal; out float vZ;
    void main() {
      vUv=uv; vColor=color; vWorld=world; vMode=mode; vNormal=normal; vZ=position.z;
      vec2 pos=position.xy;
      // Independent per-cluster wind wave + per-frond leafy flutter on the GPU.
      if (mode.x>2.5 && windScale>0.) {
        float clusterPhase=world.x*.0048+world.z*.0041+color.b*6.2831;
        // Broad traveling breeze across the crown: each mass sways on its own beat.
        float gust=sin(windTime*1.35+clusterPhase)*.62+sin(windTime*2.45+clusterPhase*1.37+world.y*.0045)*.38;
        float swayAmp=(11.+color.g*9.)*windScale;
        pos.x+=gust*swayAmp;
        pos.y+=sin(windTime*1.9+clusterPhase*1.2)*swayAmp*.28;
        // Outer 3D oak leaf fronds flutter faster & looser at their tips for airy anime motion.
        if (mode.x>3.5) {
          float tip=length(uv-vec2(.5))*1.8;
          float fPhase=world.x*.029-world.z*.023+world.y*.017;
          float flutter=sin(windTime*3.6+fPhase)*.65+sin(windTime*5.4+fPhase*1.5)*.35;
          float fAmp=(7.5+color.r*6.)*tip*windScale;
          pos.x+=flutter*fAmp;
          pos.y+=cos(windTime*4.1+fPhase)*fAmp*.45;
        }
      }
      gl_Position=vec4(pos.x/size.x*2.-1., 1.-pos.y/size.y*2., position.z, 1.);
    }`;
  // mode.x: 0 flat colour, 1 cel-shaded bark, 2 painted image, 3 3D cel foliage, 4 3D oak frond.
  // mode.y: stain near the ground (for bark/flat).
  const fragmentSource = `#version 300 es
    precision highp float;
    in vec2 vUv; in vec4 vColor; in vec3 vWorld; flat in vec2 vMode; in vec3 vNormal; in float vZ;
    uniform sampler2D wood, art, leafNoise, frond;
    uniform vec3 sun, eye;
    uniform vec4 skyWash;
    uniform float maxZ;
    out vec4 result;

    // Flat paint areas with soft-edged borders. Brush strokes push the borders around,
    // so each shadow edge looks drawn along the grain instead of following the mesh.
    vec3 celBark() {
      vec3 n=normalize(vNormal);
      vec4 brush=texture(wood,vUv), broad=texture(wood,vUv*vec2(.5,.31)+vec2(.37,.19));
      vec4 fine=texture(wood,vUv*vec2(2.,2.6)+vec2(.11,.53));
      // Hard thresholds keep the carved edges crisp instead of soft and plastic.
      float groove=smoothstep(.30,.55,brush.r), ridge=smoothstep(.30,.60,brush.g);
      float crack=smoothstep(.25,.60,brush.b)*.6+smoothstep(.30,.65,fine.b)*.5;
      // The bark breaks up the light, so no smooth gradient reads as plastic.
      float tone=dot(n,sun)*.42+.52+(ridge-groove)*.2+(broad.g-broad.r)*.18+(fine.g-fine.b)*.06;
      // Matte, muted wood: the lightest tone stays well below a shine.
      vec3 colour=vec3(.200,.190,.225);
      colour=mix(colour,vec3(.320,.290,.280),smoothstep(.405,.425,tone));
      colour=mix(colour,vec3(.440,.395,.350),smoothstep(.625,.645,tone));
      colour=mix(colour,vec3(.545,.495,.425),smoothstep(.825,.850,tone));
      // Warm and cool patches across the trunk, like lichen and weathered wood.
      float weather=sin(vWorld.x*.047+vWorld.y*.029)*sin(vWorld.z*.041-vWorld.y*.017)+(broad.r-.3)*.6;
      colour*=mix(vec3(.94,.97,1.02),vec3(1.03,1.,.95),smoothstep(-.4,.4,weather));
      colour=mix(colour,vec3(.13,.10,.15),groove*.82);
      colour=mix(colour,colour*vec3(.55,.52,.62),clamp(crack,0.,1.)*.75);
      colour+=vec3(.06,.05,.035)*ridge*smoothstep(.50,.78,tone);
      // Sky light catches the turning edge.
      float rim=smoothstep(.58,.80,1.-max(dot(n,eye),0.));
      colour=mix(colour,vec3(.600,.690,.735),rim*(1.-smoothstep(.55,.85,tone))*.07);
      return colour;
    }

    // Triplanar world-space leaf brushwork so painted foliage clusters stay locked to
    // the 3D volume with zero UV stretching or camera-facing swimming.
    vec4 sampleLeafBrush(vec3 p, vec3 n, float scale) {
      vec3 w=abs(n);
      w=pow(w,vec3(3.));
      w/=max(w.x+w.y+w.z,1e-4);
      vec4 x=texture(leafNoise,p.zy*scale);
      vec4 y=texture(leafNoise,p.xz*scale);
      vec4 z=texture(leafNoise,p.xy*scale);
      return x*w.x+y*w.y+z*w.z;
    }

    // Ghibli / anime cel-shaded oak canopy: fluffy leafy silhouette, crisp cel steps,
    // cool teal-indigo shadow pockets, warm golden sun-rims, and subtle anime ink edges.
    vec3 celFoliage(float frondShade, float frondLit, float frondInk, float isFrond) {
      vec3 n=normalize(vNormal);
      float ao=vColor.r;
      float crownH=vColor.g;
      float variation=vColor.b;
      vec4 coarse=sampleLeafBrush(vWorld,n,.0075);
      vec4 detail=sampleLeafBrush(vWorld+vec3(41.,17.,29.),n,.0185);
      float ndl=dot(n,sun);
      // Leaf-shaped brush strokes break the shadow edge into crisp anime foliage clusters.
      float breakUp=(coarse.g-coarse.r)*.23+(detail.g-detail.r)*.15+(frondLit-frondShade)*.24;
      float tone=ndl*.50+.50+(ao-.56)*.44+(crownH-.45)*.16+breakUp+isFrond*.09;

      // Five crisp anime-painted oak tones (cool teal-slate shadows -> sunny lime-gold tips).
      vec3 colour=vec3(.115,.220,.228);                                                  // cool anime shadow pocket
      colour=mix(colour,vec3(.185,.345,.275),smoothstep(.27,.305,tone));                 // deep moss green
      colour=mix(colour,vec3(.315,.485,.282),smoothstep(.455,.490,tone));                // vibrant oak midtone
      colour=mix(colour,vec3(.525,.648,.295),smoothstep(.655,.690,tone));                // sunlit olive-green
      colour=mix(colour,vec3(.825,.855,.405),smoothstep(.825,.860,tone));                // bright anime sun tips

      // Subtle cool-to-warm painterly shift across clusters.
      float patchShift=sin(vWorld.x*.021+vWorld.z*.019)*cos(vWorld.y*.025)+(variation-.5)*.75;
      colour*=mix(vec3(.92,.98,1.05),vec3(1.06,1.01,.92),smoothstep(-.55,.55,patchShift));

      // Dark painterly leaf crevices for fluffy layered depth.
      float crevice=smoothstep(.40,.72,coarse.r*.62+detail.r*.48+frondShade*.52);
      colour=mix(colour,vec3(.090,.175,.185),crevice*(1.-smoothstep(.62,.92,tone))*.46);

      // Crisp sunlit leaf sparkles / dappled highlights on the lit side.
      float fleck=smoothstep(.50,.72,detail.g*.72+frondLit*.62)*smoothstep(.54,.78,tone);
      colour=mix(colour,vec3(.910,.925,.510),fleck*.45);

      // Subtle anime ink outline along shaded leaf edges (vanishes into gold on sunlit tips).
      float inkEdge=smoothstep(.45,.82,frondInk)*isFrond;
      colour=mix(colour,vec3(.105,.185,.175),inkEdge*(1.-smoothstep(.65,.92,tone))*.58);

      // Sky-blue rim bounce on upper fluffy tufts + warm anime backlit translucency.
      float rim=smoothstep(.46,.82,1.-abs(dot(n,eye)));
      float skyCatch=smoothstep(-.1,.7,n.y);
      colour=mix(colour,vec3(.680,.835,.720),rim*skyCatch*(.14+isFrond*.12));
      float sunRim=smoothstep(.35,.85,ndl)*rim*isFrond;
      colour=mix(colour,vec3(.95,.96,.58),sunRim*.38);
      float sss=pow(max(dot(-eye,sun),0.),2.)*smoothstep(.30,.82,ao);
      colour+=vec3(.16,.18,.04)*sss*(.35+isFrond*.85);
      return colour;
    }

    void main() {
      if (vZ > maxZ) discard;
      float ground=1.8*sin(vWorld.x*.103+vWorld.z*.064)+1.2*sin(vWorld.z*.137-vWorld.x*.041);
      float height=vWorld.y-ground;
      if (height<0.) discard;
      if (vMode.x<.5) {
        result=vec4(vColor.rgb*vColor.a,vColor.a);
      } else if (vMode.x<1.5) {
        result=vec4(celBark(),1.);
      } else if (vMode.x<2.5) {
        result=texture(art,vUv);
      } else if (vMode.x<3.5) {
        result=vec4(celFoliage(0.,0.,0.,0.),1.);
      } else {
        vec4 f=texture(frond,vUv);
        if (f.a<.46) discard;
        result=vec4(celFoliage(f.r,f.g,f.b,1.),1.);
      }
      if (vMode.y>.5) {
        // Pale light bouncing off the ground settles the roots into the scene.
        float t=clamp((vWorld.y-vMode.y+1000.)/24.,0.,1.);
        result.rgb=mix(result.rgb,vec3(.44,.42,.41)*result.a,(1.-t)*(1.-t)*.55);
      }
      if (skyWash.a>.001) {
        result.rgb=mix(result.rgb,skyWash.rgb*result.a,skyWash.a);
      }
    }`;
  const program = gl.createProgram();
  for (const [type,source] of [[gl.VERTEX_SHADER,vertexSource],[gl.FRAGMENT_SHADER,fragmentSource]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader,source);
    gl.compileShader(shader);
    gl.attachShader(program,shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program,gl.LINK_STATUS)) return null;

  const STRIDE = 17;
  let data = new Float32Array(STRIDE*65536), length = 0;
  let buffer, textures, woodTexture, foliageTile, frondTexture, bound;
  let sizeAt, sunAt, eyeAt, windTimeAt, windScaleAt, skyWashAt, maxZAt;
  let cachedOpaqueVerts = 0, cachedSpriteBatches = [];
  let cachedViewW = 0, cachedViewH = 0, cachedSun = [0,1,0], cachedEye = [0,0,1];
  function setup() {
    gl.useProgram(program);
    sizeAt = gl.getUniformLocation(program,"size");
    sunAt = gl.getUniformLocation(program,"sun");
    eyeAt = gl.getUniformLocation(program,"eye");
    windTimeAt = gl.getUniformLocation(program,"windTime");
    windScaleAt = gl.getUniformLocation(program,"windScale");
    skyWashAt = gl.getUniformLocation(program,"skyWash");
    maxZAt = gl.getUniformLocation(program,"maxZ");
    gl.uniform1i(gl.getUniformLocation(program,"wood"),0);
    gl.uniform1i(gl.getUniformLocation(program,"art"),1);
    gl.uniform1i(gl.getUniformLocation(program,"leafNoise"),2);
    gl.uniform1i(gl.getUniformLocation(program,"frond"),3);
    buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    let offset = 0;
    for (const [name,count] of [["position",3],["uv",2],["color",4],["world",3],["mode",2],["normal",3]]) {
      const at = gl.getAttribLocation(program,name);
      gl.enableVertexAttribArray(at);
      gl.vertexAttribPointer(at,count,gl.FLOAT,false,STRIDE*4,offset*4);
      offset += count;
    }
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
    textures = new Map();
    woodTexture = foliageTile = frondTexture = bound = null;
    cachedOpaqueVerts = 0;
    cachedSpriteBatches = [];
  }
  setup();
  let lost = false;
  surface.addEventListener("webglcontextlost",(event) => { event.preventDefault(); lost=true; });
  surface.addEventListener("webglcontextrestored",() => { setup(); lost=false; sceneKey=""; render(); });

  function upload(image,unit,wrap) {
    const texture = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0+unit);
    gl.bindTexture(gl.TEXTURE_2D,texture);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,wrap);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,wrap);
    // Bark and foliage cards are seen at grazing angles; keep them sharp there.
    const aniso=gl.getExtension("EXT_texture_filter_anisotropic");
    if (aniso) gl.texParameterf(gl.TEXTURE_2D,aniso.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
    return texture;
  }

  // Ground sprite textures only change when regenerated, so re-upload on a new version.
  function artTexture(key,image,version) {
    let entry = textures.get(key);
    if (!entry || entry.image!==image || entry.version!==version) {
      if (entry) gl.deleteTexture(entry.texture);
      entry = { image,version,texture:upload(image,1,gl.CLAMP_TO_EDGE) };
      textures.set(key,entry);
      bound = entry.texture;
    }
    return entry.texture;
  }

  function flush() {
    if (!length) return;
    gl.bufferData(gl.ARRAY_BUFFER,data.subarray(0,length),gl.STREAM_DRAW);
    gl.drawArrays(gl.TRIANGLES,0,length/STRIDE);
    length = 0;
  }

  const plain = [1,1,1,1];
  const colors = new Map();
  function rgba(hex) {
    let value = colors.get(hex);
    if (!value) {
      value = [1,3,5,7].map((i) => i<hex.length ? parseInt(hex.slice(i,i+2),16)/255 : 1);
      colors.set(hex,value);
    }
    return value;
  }

  // Draw a single lobed oak leaf silhouette onto a 2D canvas, with optional anime ink edge
  // encoded in the blue channel so the shader draws crisp line-art on shaded rims.
  function oakLeaf(pen, x, y, len, wid, angle, fill, inkWidth = 0) {
    pen.save();
    pen.translate(x, y);
    pen.rotate(angle);
    pen.beginPath();
    pen.moveTo(-len*.48, 0);
    pen.bezierCurveTo(-len*.34, -wid*.48, -len*.16, -wid*.28, -len*.08, -wid*.55);
    pen.bezierCurveTo(len*.04, -wid*.72, len*.16, -wid*.34, len*.26, -wid*.48);
    pen.bezierCurveTo(len*.40, -wid*.44, len*.48, -wid*.18, len*.54, 0);
    pen.bezierCurveTo(len*.48, wid*.18, len*.40, wid*.44, len*.26, wid*.48);
    pen.bezierCurveTo(len*.16, wid*.34, len*.04, wid*.72, -len*.08, wid*.55);
    pen.bezierCurveTo(-len*.16, wid*.28, -len*.34, wid*.48, -len*.48, 0);
    pen.closePath();
    if (inkWidth > 0) {
      pen.strokeStyle = "rgb(140,40,255)";
      pen.lineWidth = inkWidth;
      pen.lineJoin = "round";
      pen.stroke();
    }
    pen.fillStyle = fill;
    pen.fill();
    pen.restore();
  }

  // Seamless 512x512 oak foliage brushwork tile. Red: deep crevices between leaf clusters.
  // Green: sunlit leaf highlights. Blue: fine leaf grain.
  function foliageBrushwork() {
    const tile = document.createElement("canvas");
    const size = tile.width = tile.height = 512;
    const pen = tile.getContext("2d");
    pen.fillStyle = "rgb(70,60,40)";
    pen.fillRect(0, 0, size, size);
    let state = 918273;
    const noise = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296;
    const wrapLeaf = (x, y, len, wid, ang, col) => {
      for (const dx of [-size, 0, size]) for (const dy of [-size, 0, size]) {
        if (x + dx < -len || x + dx > size + len || y + dy < -len || y + dy > size + len) continue;
        oakLeaf(pen, x + dx, y + dy, len, wid, ang, col);
      }
    };
    // Dark leaf crevices (red channel).
    for (let i = 0; i < 200; i++) {
      const x = noise() * size, y = noise() * size;
      const len = 26 + noise() * 32, wid = len * (.55 + noise() * .2);
      wrapLeaf(x, y, len, wid, noise() * Math.PI * 2, `rgba(${170 + Math.floor(noise()*75)},30,35,.68)`);
    }
    // Mid & bright sunlit leaf clusters (green channel).
    for (let i = 0; i < 280; i++) {
      const x = noise() * size, y = noise() * size;
      const len = 20 + noise() * 28, wid = len * (.52 + noise() * .22);
      const lit = 140 + Math.floor(noise() * 115);
      wrapLeaf(x, y, len, wid, noise() * Math.PI * 2, `rgba(24,${lit},${60 + Math.floor(noise()*80)},.76)`);
    }
    return tile;
  }

  // Fluffy, airy anime oak leaf cluster card (256x256): scattered outer sprigs with
  // breathing sky-gaps, crisp blue-channel ink contours, and safe transparent margins
  // so CLAMP_TO_EDGE never stretches edge pixels into streaks.
  function oakFrondArt() {
    const tile = document.createElement("canvas");
    const size = tile.width = tile.height = 256;
    const pen = tile.getContext("2d");
    pen.clearRect(0, 0, size, size);
    let state = 33719;
    const noise = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296;
    const cx = size * .5, cy = size * .5;
    // Loose wispy outer sprigs kept safely inside [12..244] so edges stay alpha=0.
    const sprigs = 14;
    for (let i = 0; i < sprigs; i++) {
      const ang = (i / sprigs) * Math.PI * 2 + (noise() - .5) * .32;
      const dist = 48 + noise() * 28;
      const len = 34 + noise() * 18, wid = len * (.54 + noise() * .16);
      const shade = Math.floor(25 + noise() * 55);
      const lit = Math.floor(155 + noise() * 100);
      oakLeaf(pen, cx + Math.cos(ang)*dist, cy + Math.sin(ang)*dist, len, wid, ang + (noise()-.5)*.45, `rgb(${shade},${lit},30)`, 3.0);
      // Small airy satellite leaf tip well within the texture margin.
      if (i % 2 === 0) {
        const satDist = dist + 14 + noise() * 7;
        const satAng = ang + (noise() - .5) * .38;
        oakLeaf(pen, cx + Math.cos(satAng)*satDist, cy + Math.sin(satAng)*satDist, 20 + noise()*10, 13, satAng, `rgb(18,${185 + Math.floor(noise()*70)},20)`, 2.4);
      }
    }
    // Mid-ring overlapping leaves with darker crevice values & breathing gaps.
    for (let i = 0; i < 12; i++) {
      const ang = (i / 12) * Math.PI * 2 + .22 + (noise() - .5) * .40;
      const dist = 22 + noise() * 22;
      const len = 38 + noise() * 18, wid = len * (.58 + noise() * .14);
      const shade = Math.floor(115 + noise() * 90);
      const lit = Math.floor(90 + noise() * 115);
      oakLeaf(pen, cx + Math.cos(ang)*dist, cy + Math.sin(ang)*dist, len, wid, ang, `rgb(${shade},${lit},40)`, 2.6);
    }
    // Bright sunlit center leaf tuft.
    for (let i = 0; i < 5; i++) {
      const ang = (i / 5) * Math.PI * 2 + .5;
      oakLeaf(pen, cx + Math.cos(ang)*10, cy + Math.sin(ang)*10, 34, 20, ang, "rgb(30,230,30)", 2.2);
    }
    // Guarantee a 4px clean transparent border around the entire texture.
    pen.clearRect(0, 0, size, 4);
    pen.clearRect(0, size - 4, size, 4);
    pen.clearRect(0, 0, 4, size);
    pen.clearRect(size - 4, 0, 4, size);
    return tile;
  }

  // Bark brushwork, drawn once. One tile covers about 54 x 146 world units, so plates and
  // grooves are sized to stay readable from afar. Red: deep grooves and breaks between
  // plates. Green: lit lips on the plate edges. Blue: fine cracks for close views.
  function brushwork() {
    const tile=document.createElement("canvas");
    const size=tile.width=tile.height=1024;
    const pen=tile.getContext("2d");
    pen.fillStyle="#000";
    pen.fillRect(0,0,size,size);
    pen.globalCompositeOperation="lighter";
    pen.lineCap=pen.lineJoin="round";
    let state=48271;
    const noise=()=>(state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296;
    // A wobbly line drawn nine times so it wraps around every tile edge.
    const line=(points,width,colour)=>{
      pen.strokeStyle=colour;
      pen.lineWidth=width;
      for (const dx of [-size,0,size]) for (const dy of [-size,0,size]) {
        pen.beginPath();
        for (const [x,y] of points) pen.lineTo(x+dx,y+dy);
        pen.stroke();
      }
    };
    // Vertical grooves; the wobble repeats exactly over the tile height.
    const columns=6, step=size/columns, grooves=[];
    for (let c=0;c<columns;c++) {
      const x0=(c+.5+(noise()-.5)*.35)*step, a=noise()*6.3, b=noise()*6.3, k=1+Math.floor(noise()*2);
      const at=(y)=>x0+18*Math.sin(2*Math.PI*k*y/size+a)+9*Math.sin(2*Math.PI*3*y/size+b);
      grooves.push(at);
      for (let y=0;y<size;y+=32) {
        const width=20+12*Math.sin(2*Math.PI*2*y/size+a);
        line([[at(y),y],[at(y+33),y+33]],width,"rgb(255,0,0)");
        line([[at(y)+width*.72,y],[at(y+33)+width*.72,y+33]],width*.32,"rgb(0,210,0)");
      }
    }
    // Horizontal breaks split each strip into plates.
    for (let c=0;c<columns;c++) {
      const left=grooves[c], right=grooves[(c+1)%columns], wrap=c===columns-1 ? size : 0;
      for (let n=0;n<3;n++) {
        const y=(n+noise()*.8)*size/3, tilt=(noise()-.5)*60, width=7+noise()*6;
        const from=left(y), to=right(y+tilt)+wrap;
        const points=[0,.25,.5,.75,1].map((t)=>[from+(to-from)*t,y+tilt*t+(t%1 ? (noise()-.5)*22 : 0)]);
        line(points,width,"rgb(220,0,0)");
        line(points.map(([x,py])=>[x,py+width*.9]),width*.4,"rgb(0,170,0)");
      }
    }
    // Shallow splits inside the plates.
    for (let i=0;i<70;i++) {
      const x=noise()*size, y=noise()*size, length=60+noise()*180, lean=(noise()-.5)*16;
      line([[x,y],[x+lean,y+length*.5],[x-lean*.5,y+length]],3+noise()*6,"rgb(140,0,0)");
    }
    // Fine cracks and grain.
    for (let i=0;i<650;i++) {
      const x=noise()*size, y=noise()*size, length=14+noise()*70, lean=(noise()-.5)*10;
      line([[x,y],[x+lean,y+length]],1.5+noise()*3,"rgb(0,0,255)");
    }
    return tile;
  }

  const noClip = [0,1000,0], noNormal = [0,1,0];
  // Convert projected camera-space depth (larger = closer to camera) to WebGL NDC z (-1 = near).
  const ndcZ = (depth, bias = 0) => Math.max(-.98, Math.min(.98, -(depth || 0) / 3200 + bias));

  function vertex(p,u,v,color,alpha,world,mode,stain,normal=noNormal,zBias=0) {
    if (length+STRIDE>data.length) {
      const bigger = new Float32Array(data.length*2);
      bigger.set(data);
      data = bigger;
    }
    data[length++]=p.x; data[length++]=p.y; data[length++]=ndcZ(p.depth, zBias);
    data[length++]=u; data[length++]=v;
    data[length++]=color[0]; data[length++]=color[1]; data[length++]=color[2]; data[length++]=color[3]*alpha;
    data[length++]=world[0]; data[length++]=world[1]; data[length++]=world[2];
    data[length++]=mode; data[length++]=stain;
    data[length++]=normal[0]; data[length++]=normal[1]; data[length++]=normal[2];
  }

  // The clip test needs a world position at every corner, including ink off the face.
  function flat(points,hex,world) {
    const color = rgba(hex);
    for (let i=2;i<points.length;i++) {
      for (const k of [0,i-1,i]) vertex(points[k],0,0,color,1,world ? world[k] : noClip,0,0);
    }
  }

  function stroke(a,b,width,hex,alpha,wa,wb) {
    const dx=b.x-a.x, dy=b.y-a.y, span=Math.hypot(dx,dy);
    if (!span) return;
    const nx=-dy/span*width/2, ny=dx/span*width/2;
    const color=rgba(hex);
    const corners=[
      [{x:a.x+nx,y:a.y+ny,depth:a.depth},wa],[{x:b.x+nx,y:b.y+ny,depth:b.depth},wb],
      [{x:b.x-nx,y:b.y-ny,depth:b.depth},wb],[{x:a.x-nx,y:a.y-ny,depth:a.depth},wa]
    ];
    for (const k of [0,1,2,0,2,3]) vertex(corners[k][0],0,0,color,alpha,corners[k][1],0,0,noNormal,-.0012);
  }

  // Line art only where a limb turns away: no scratches or patches on each facet.
  function ink(face,points,eye,view) {
    const width=Math.max(.7,Math.min(1.8,1.15*view.scale));
    for (const [edge,a,b] of [[0,0,3],[1,1,2]]) {
      if (dot(mesh[face.edges[edge]].normal,eye)>=0) continue;
      // Opaque pieces that overlap a little read as one unbroken line.
      const from=points[a], to=points[b];
      const span=Math.hypot(to.x-from.x,to.y-from.y)||1;
      const dx=(to.x-from.x)/span*width*.5, dy=(to.y-from.y)/span*width*.5;
      stroke(
        {x:from.x-dx,y:from.y-dy,depth:from.depth},
        {x:to.x+dx,y:to.y+dy,depth:to.depth},
        width,"#3a2c38",1,face.points[a],face.points[b]
      );
    }
  }

  function bark(face,points) {
    const [u0,v0,u1,v1]=face.barkUV;
    // Faces touching the ground carry the ground height for their bounce light.
    let stain=0;
    if (face.points.some((p) => p[1]<24)) {
      const [x,,z]=lerp(face.points[0],face.points[2],.5);
      stain=groundHeight(x,z)+1000;
    }
    const uvs=[[u0,v0],[u1,v0],[u1,v1],[u0,v1]];
    for (const k of [0,1,3,2,3,1]) vertex(points[k],uvs[k][0],uvs[k][1],plain,1,face.points[k],1,stain,face.smooth[k]);
  }

  function canopyTri(tri,points) {
    for (let k=0;k<3;k++) {
      vertex(points[k],0,0,tri.meta[k],1,tri.points[k],3,0,tri.smooth[k]);
    }
  }

  function canopyFrond(frondItem,points) {
    const u0 = frondItem.flip > 0 ? 0 : 1, u1 = 1 - u0;
    const uvs = [[u0,0],[u1,0],[u1,1],[u0,1]];
    for (const k of [0,1,2,0,2,3]) {
      vertex(points[k],uvs[k][0],uvs[k][1],frondItem.meta,1,frondItem.points[k],4,0,frondItem.normal,-.0005);
    }
  }

  function quad(corners,texture,depth) {
    if (bound!==texture) {
      flush();
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D,texture);
      bound=texture;
    }
    const uvs=[[0,0],[1,0],[1,1],[0,1]];
    for (const k of [0,1,2,0,2,3]) {
      const c = corners[k];
      vertex({x:c.x,y:c.y,depth},uvs[k][0],uvs[k][1],plain,1,noClip,2,0);
    }
  }

  // Corners of a w by h picture centred on a point, then flipped and rotated.
  function placed(x,y,left,top,w,h,rotation=0,flip=1) {
    const c=Math.cos(rotation), s=Math.sin(rotation);
    return [[left,top],[left+w,top],[left+w,top+h],[left,top+h]].map(([px,py]) => ({
      x:x+c*px*flip-s*py, y:y+s*px*flip+c*py
    }));
  }

  function parseWash(washStr) {
    if (!washStr) return [0, 0, 0, 0];
    const m = washStr.match(/[\d.]+/g);
    if (!m || m.length < 4) return [0, 0, 0, 0];
    return [Number(m[0]) / 255, Number(m[1]) / 255, Number(m[2]) / 255, Number(m[3])];
  }

  function renderCached(pen, view, seconds, animate, washStr, maxZ = 2.0, box = null) {
    if (!cachedOpaqueVerts && !cachedSpriteBatches.length) return false;
    if (surface.width !== canvas.width || surface.height !== canvas.height) {
      surface.width = canvas.width;
      surface.height = canvas.height;
    }
    let sx = 0, sy = 0, sw = surface.width, sh = surface.height, syTop = 0;
    if (box) {
      const dpr = surface.width / view.width;
      sx = Math.max(0, Math.floor(box.x * dpr));
      syTop = Math.max(0, Math.floor(box.y * dpr));
      const ex = Math.min(surface.width, Math.ceil((box.x + box.w) * dpr));
      const ey = Math.min(surface.height, Math.ceil((box.y + box.h) * dpr));
      sw = ex - sx;
      sh = ey - syTop;
      if (sw <= 0 || sh <= 0) return true;
      sy = surface.height - ey;
      gl.enable(gl.SCISSOR_TEST);
      gl.scissor(sx, sy, sw, sh);
    }
    gl.viewport(0, 0, surface.width, surface.height);
    gl.uniform2f(sizeAt, cachedViewW, cachedViewH);
    gl.uniform3fv(sunAt, cachedSun);
    gl.uniform3fv(eyeAt, cachedEye);
    gl.uniform1f(windTimeAt, seconds);
    gl.uniform1f(windScaleAt, animate ? view.scale : 0);
    const wash = parseWash(washStr);
    gl.uniform4f(skyWashAt, wash[0], wash[1], wash[2], wash[3]);
    gl.uniform1f(maxZAt, maxZ);

    gl.clearColor(0, 0, 0, 0);
    gl.depthMask(true);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, woodTexture);
    gl.activeTexture(gl.TEXTURE2);
    gl.bindTexture(gl.TEXTURE_2D, foliageTile);
    gl.activeTexture(gl.TEXTURE3);
    gl.bindTexture(gl.TEXTURE_2D, frondTexture);

    if (cachedOpaqueVerts > 0) {
      gl.drawArrays(gl.TRIANGLES, 0, cachedOpaqueVerts);
    }
    if (!box && cachedSpriteBatches.length) {
      gl.depthMask(false);
      gl.activeTexture(gl.TEXTURE1);
      for (const batch of cachedSpriteBatches) {
        gl.bindTexture(gl.TEXTURE_2D, batch.texture);
        gl.drawArrays(gl.TRIANGLES, batch.start, batch.count);
      }
      gl.depthMask(true);
    }
    if (box) {
      gl.disable(gl.SCISSOR_TEST);
      const dpr = surface.width / view.width;
      pen.drawImage(surface, sx, syTop, sw, sh, sx / dpr, syTop / dpr, sw / dpr, sh / dpr);
    } else {
      pen.drawImage(surface, 0, 0, view.width, view.height);
    }
    return true;
  }

  function draw(tree,view,pen) {
    if (surface.width!==canvas.width || surface.height!==canvas.height) {
      surface.width=canvas.width;
      surface.height=canvas.height;
    }
    if (!woodTexture) woodTexture=upload(brushwork(),0,gl.REPEAT);
    if (!foliageTile) foliageTile=upload(foliageBrushwork(),2,gl.REPEAT);
    if (!frondTexture) frondTexture=upload(oakFrondArt(),3,gl.CLAMP_TO_EDGE);

    const eye=[view.sinYaw*view.cosPitch,view.sinPitch,view.cosYaw*view.cosPitch];
    // The sun leans with the camera so the far side of the tree never goes flat and dark.
    const side=[.62*view.cosYaw+.55*view.sinYaw,.5,-.62*view.sinYaw+.55*view.cosYaw];
    cachedSun = unit(light.map((v,axis) => v*.55+side[axis]*.6));
    cachedEye = eye;
    cachedViewW = view.width;
    cachedViewH = view.height;
    length = 0;

    // Pass 1 (opaque + alpha-tested with hardware depth buffer):
    // Ground stones, cel-shaded bark & ink, 3D canopy volumes, and fixed 3D oak leaf fronds.
    const sprites = [];
    for (const piece of tree.ground) {
      const points = piece.vertices.map(project);
      if (piece.sprite) {
        sprites.push({ piece, p:points[0] });
      } else {
        flat(points, piece.color, piece.vertices);
      }
    }
    for (const face of tree.faces) {
      if (dot(face.normal,eye)<-.08) continue;
      const points = face.points.map(project);
      bark(face,points);
      if (face.edges) ink(face,points,eye,view);
    }
    for (const tri of tree.canopyTris) {
      if (dot(tri.normal,eye)<-.08) continue;
      canopyTri(tri, tri.points.map(project));
    }
    for (const frondItem of tree.canopyFronds) {
      // Skip cards viewed nearly edge-on so flat planes never collapse into thin streaks;
      // the intersecting 60°/90° sibling cards keep the cluster full from every angle.
      if (Math.abs(dot(frondItem.planeNormal, eye)) < .18) continue;
      canopyFrond(frondItem, frondItem.points.map(project));
    }
    cachedOpaqueVerts = length / STRIDE;

    // Pass 2 (soft-alpha ground sprites): appended into the same GPU buffer so per-frame
    // wind animation only updates a single uniform without re-uploading vertices.
    cachedSpriteBatches = [];
    if (sprites.length) {
      sprites.sort((a,b) => a.p.depth - b.p.depth);
      const uvs = [[0,0],[1,0],[1,1],[0,1]];
      for (const { piece, p } of sprites) {
        const tex = artTexture(piece.sprite, piece.sprite, crater.rim ? 1 : 0);
        const start = length / STRIDE;
        const span = piece.width * p.factor;
        const width = span * (.62 + .38 * Math.abs(Math.cos(piece.angle - view.yaw)));
        const corners = placed(p.x, p.y, -width/2, -span*.15, width, span*.195);
        for (const k of [0,1,2,0,2,3]) {
          const c = corners[k];
          vertex({x:c.x, y:c.y, depth:p.depth}, uvs[k][0], uvs[k][1], plain, 1, noClip, 2, 0);
        }
        const count = length / STRIDE - start;
        const prev = cachedSpriteBatches[cachedSpriteBatches.length - 1];
        if (prev && prev.texture === tex) prev.count += count;
        else cachedSpriteBatches.push({ texture: tex, start, count });
      }
    }

    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data.subarray(0, length), gl.STATIC_DRAW);
    length = 0;

    renderCached(pen, view, 0, false, "");

    const visible = [];
    for (const layer of tree.layers) {
      if (!layer.count) continue;
      tree.addVisible(layer, project([layer.x,layer.y,layer.z]), view, visible);
    }
    return visible;
  }

  // Images opened straight from disk may not be uploaded to WebGL; fall back then.
  let blocked = false;
  return {
    // Gives back the vertex buffer and the drawing surface when a sheet is torn down.
    release() {
      data = new Float32Array(STRIDE*65536);   // the batch grew with the old tree: start small again
      length = 0;
      cachedOpaqueVerts = 0;
      cachedSpriteBatches = [];
      try {
        if (buffer && !lost) { gl.bindBuffer(gl.ARRAY_BUFFER,buffer); gl.bufferData(gl.ARRAY_BUFFER,1,gl.STATIC_DRAW); }
      } catch {}
      surface.width = 1;
      surface.height = 1;
    },
    draw(tree,view,pen) {
      if (lost || blocked) return null;
      try { return draw(tree,view,pen); }
      catch (error) {
        if (error.name!=="SecurityError") throw error;
        blocked=true;
        length=0;
        cachedOpaqueVerts=0;
        cachedSpriteBatches=[];
        return null;
      }
    },
    drawWind(pen,view,seconds,animate,washStr) {
      if (lost || blocked) return false;
      try { return renderCached(pen,view,seconds,animate,washStr); }
      catch { return false; }
    },
    // Redraw only the parts of the tree closer to the camera than `depth` inside `box`,
    // so foreground foliage and limbs occlude the hanging lantern cleanly.
    drawFront(pen,view,seconds,animate,washStr,depth,box) {
      if (lost || blocked) return false;
      try { return renderCached(pen,view,seconds,animate,washStr,ndcZ(depth,-.001),box); }
      catch { return false; }
    }
  };
})();
