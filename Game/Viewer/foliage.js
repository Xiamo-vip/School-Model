/* V20 · Shared GPU vegetation path. glTF +Y up, forward +Z, metres.
   All instance matrices use positive uniform scale. No per-vertex CPU updates. */
'use strict';
window.V20Trees = ((T) => {
  const TAU = Math.PI * 2;
  const uniforms = {
    uTreeTime: { value: 0 },
    uTreeWind: { value: 0.70 },
    uTreeDebug: { value: 0 }
  };

  // Identical lake and tree-viewer kernel. Input p is relative to the pivot
  // after instance rotation/scale; world-space delta is converted back once.
  const treeMotion = `
    vec3 v20TreeDelta(vec3 p, vec4 w, float t, float S, vec3 origin, float strength) {
      float gust = dot(origin.xz, vec2(.087, .034));
      float surge = .66 + .34 * sin(.73*t - gust);
      float lockRoot = smoothstep(.02, .12, p.y) * clamp(9.*(w.g+w.r), 0., 1.);
      float sway = (.055*w.r + .0035*p.y) * (.55 + sin(1.42*t - gust + S));
      float q = (2.*w.a - 1.) * clamp(9.*w.g, 0., 1.);
      float B = w.g * (.037*sin(3.34*t + S) + .015*sin(5.95*t + S))
                + .009*q*cos(3.34*t + S);
      float tip = smoothstep(.48, .86, w.b);
      float F = w.b*.016*sin(14.81*t + S + tip*(6.283185307*w.a + dot(p, vec3(2.1,2.7,2.4))));
      return vec3(sway+B+F, .35*B-F, .31*sway+.51*B+.65*F) * (lockRoot*surge*strength);
    }
  `;
  // Instance data: signed complementary coverage, phase angle, atlas index, tint.
  const wind = `
    vTreeData = iTreeData;
    vWeight = clamp(_wind, 0., 1.);
    vec3 origin = (modelMatrix * instanceMatrix[3]).xyz;
    vec3 pWorld = mat3(instanceMatrix) * transformed;
    float size = length(instanceMatrix[0].xyz);
    vec3 delta = v20TreeDelta(pWorld, vWeight, uTreeTime, iTreeData.y, origin, uTreeWind);
    transformed += transpose(mat3(instanceMatrix)) * delta / max(size*size, 0.0001);
  `;
  const noise = `
    float treeNoise(vec2 p) {
      return fract(52.9829189 * fract(dot(p,vec2(0.06711056,0.00583715))));
    }
  `;
  const dither = `
    float fraction = vTreeData.x;
    if (fraction < 1.0) {
      float n = treeNoise(gl_FragCoord.xy);
      if (fraction > 0.0 ? n >= fraction : n < -fraction) discard;
    }
  `;
  // Top-left cell in glTF UVs, 4 columns x 2 rows. Select two adjoining azimuths;
  // per-pixel switches avoid an eight-way hard pop and a transparent blend pass.
  const atlas = `
    #ifdef USE_MAP
      float viewIndex = vTreeData.z;
      float nextIndex = mod(floor(viewIndex) + 1.0, 8.0);
      float mixView = smoothstep(0.29,0.71,fract(viewIndex));
      float frame = (treeNoise(gl_FragCoord.yx + vec2(8.3,20.2)) < mixView) ? nextIndex : floor(viewIndex);
      vec2 shift = vec2(mod(frame,4.)*0.25, floor(frame*0.25)*0.5);
      vec2 uvTile = clamp(vMapUv, vec2(0.00075,0.0015), vec2(0.24925,0.4985));
      // Derivatives are taken before the discontinuous per-pixel tile offset.
      vec2 dx = dFdx(vMapUv);
      vec2 dy = dFdy(vMapUv);
      float footprint = max(length(dx * vec2(2048.,1024.)),length(dy * vec2(2048.,1024.)));
      float limit = min(1.,64./max(footprint,0.01));
      diffuseColor *= textureGrad(map, uvTile + shift, dx*limit, dy*limit);
    #endif
  `;
  // Thin, back-lit tissue. Direct irradiance has already passed the shadow map.
  const transmission = `
    #if NUM_DIR_LIGHTS > 0
      float backside = max(0., -dot(normal, normalize(directLight.direction)));
      float forwardScatter = pow(max(0., dot(-directLight.direction, normalize(vViewPosition))), 3.);
      vec3 tint = diffuseColor.rgb * vec3(1.13, 1.03, 0.75);
      outgoingLight += tint * directLight.color * backside * (0.108 + 0.13*forwardScatter);
      outgoingLight += 0.045 * diffuseColor.rgb;
    #endif
  `;
  function inject(mat, leaf, billboard, depth = false) {
    mat.customProgramCacheKey = () => `trees-20-w2:${leaf}:${billboard}:${depth}`;
    mat.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, uniforms);
      const varying = 'varying vec4 vTreeData; varying vec4 vWeight;\n';
      shader.vertexShader = varying + treeMotion + `
        attribute vec4 iTreeData;
        attribute vec4 _wind;
        uniform float uTreeTime, uTreeWind;
      ` + shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n' + wind);
      shader.fragmentShader = varying + 'uniform float uTreeDebug;\n' + noise + shader.fragmentShader;
      const map = billboard ? atlas : '#include <map_fragment>';
      shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', dither + map +
        (leaf && mat.map && mat.alphaTest>0 ? `
          #ifdef USE_MAP
            // Reduce the far-mask threshold where the footprint grows, never blend.
            vec2 sizePx = vec2(textureSize(map,0));
            float span = max(length(dFdx(vMapUv)*sizePx),length(dFdy(vMapUv)*sizePx));
            diffuseColor.a = min(1.,diffuseColor.a*(1.0 + 0.38*smoothstep(2.,20.,span)));
          #endif
        ` : ''));
      if (!depth) {
        const glow = leaf && !billboard && mat.isMeshStandardMaterial ? transmission : '';
        shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', glow + `
          outgoingLight *= vec3(1.+vTreeData.w,1.+0.56*vTreeData.w,1.-0.28*vTreeData.w);
          #include <opaque_fragment>
        `).replace('#include <colorspace_fragment>',`
          #include <colorspace_fragment>
          if (uTreeDebug > 0.5) gl_FragColor.rgb = vWeight.rgb;
        `);
      }
    };
    return mat;
  }
  const species = {
    kanzan:['关山樱', "Prunus ‘Kanzan’"], yoshino:['染井吉野樱','Prunus × yedoensis'],
    zelkova:['榉树','Zelkova serrata'], dawnredwood:['水杉','Metasequoia glyptostroboides'],
    blackpine:['黑松','Pinus thunbergii'], magnolia:['荷花玉兰','Magnolia grandiflora'],
    bauhinia:['洋紫荆','Bauhinia'], crape:['紫薇','Lagerstroemia indica'],
    flame:['凤凰木','Delonix regia'], whitemagnolia:['白玉兰','Magnolia denudata'],
    kawazu:['河津樱','Prunus ‘Kawazu-zakura’'], pendula:['垂枝樱','Prunus pendula'],
    tallow:['乌桕','Triadica sebifera'], trumpet:['黄花风铃木','Handroanthus'],
    podocarpus:['罗汉松','Podocarpus macrophyllus'], fanpalm:['蒲葵','Livistona chinensis'],
    royalpalm:['大王椰子','Roystonea regia'],
    camphor:['香樟','Cinnamomum camphora'], cinnamomum:['香樟','Cinnamomum camphora'],
    prunus:['樱花','Prunus'], cherry:['樱花','Prunus'], sakura:['樱花','Prunus'],
    willow:['垂柳','Salix babylonica'], salix:['垂柳','Salix babylonica'],
    pine:['松树','Pinus'], pinus:['松树','Pinus'], araucaria:['南洋杉','Araucaria'],
    jacaranda:['蓝花楹','Jacaranda mimosifolia'], palm:['棕榈','Arecaceae'],
    osmanthus:['桂花','Osmanthus fragrans'], maple:['鸡爪槭','Acer palmatum'], acer:['槭树','Acer'],
    ginkgo:['银杏','Ginkgo biloba'], banyan:['榕树','Ficus'], ficus:['榕树','Ficus']
  };
  const tri = geo => (geo.index ? geo.index.count : geo.attributes.position.count) / 3;
  function parse(scene) {
    const nodes = new Map();
    const warnings = [];
    scene.updateMatrixWorld(true);
    const rx = /^(Tree_.+)_(LOD[0123]|Impostor|Collision)$/i;
    scene.traverse(parent => {
      const m = rx.exec(parent.name);
      if (!m) return;
      const [_, name, suffix] = m;
      const key = suffix.toLowerCase();
      const lod = key === 'impostor' ? 4 : key === 'collision' ? 5 : +suffix[3];
      if (!nodes.has(name)) nodes.set(name, Array.from({length:6}, () => []));
      const parts = nodes.get(name)[lod];
      parent.traverse(child => {
        if (!child.isMesh) return;
        if (Array.isArray(child.material)) throw new Error('请按材质导出 glTF primitive：' + child.name);
        const geometry = child.geometry.clone();
        geometry.applyMatrix4(child.matrixWorld);
        const p = geometry.attributes.position;
        let w = geometry.attributes._wind;
        if (!w || w.itemSize !== 4 || w.count !== p.count) {
          if (lod < 4) throw new Error(`${parent.name} 缺少 _WIND VEC4`);
          const data = new Float32Array(4*p.count);
          if (lod === 4) for (let i=0;i<p.count;i++) data[i*4] = p.getY(i)>1 ? 1 : 0;
          w = new T.Float32BufferAttribute(data,4);
          geometry.setAttribute('_wind', w);
        }
        // Some exporters send wind simultaneously as COLOR_0 and _WIND.
        const c = geometry.attributes.color;
        if (c && c.itemSize === 4) {
          let same = true;
          for(let i=0; i<c.count; i+=Math.max(1,Math.floor(c.count/20))) {
            if(Math.abs(c.getX(i)-w.getX(i)) + Math.abs(c.getY(i)-w.getY(i)) +
               Math.abs(c.getZ(i)-w.getZ(i)) + Math.abs(c.getW(i)-w.getW(i)) > 0.02) { same=false;break; }
          }
          if(same) geometry.deleteAttribute('color');
        }
        geometry.computeBoundingBox();
        const src = child.material;
        const billboard = lod === 4;
        const leaf = billboard || src.alphaTest > 0 || src.transparent || /leaf|leav|canopy|twig|bloom|foliage|叶|花/i.test(src.name);
        let mat, depth;
        if (lod === 5) {
          mat = new T.MeshBasicMaterial({color:0xff9222,wireframe:true,depthTest:false,
            depthWrite:false,transparent:true,opacity:0.93, toneMapped:false});
        } else {
          if (billboard && !src.map) throw new Error(parent.name + ' 缺少图集');
          mat = billboard ? new T.MeshBasicMaterial({ map:src.map,color:src.color,side:T.DoubleSide }) : src.clone();
          if (leaf) mat.side = T.DoubleSide;
          if (billboard) mat.toneMapped = false;
          mat.vertexColors = Boolean(geometry.attributes.color);
          mat.transparent = false;
          mat.depthWrite = true;
          mat.alphaTest = src.map ? (src.alphaTest || (src.transparent ? 0.4 : 0)) : 0;
          mat.opacity = 1;
          for (const texture of [mat.map, mat.normalMap, mat.roughnessMap, mat.aoMap]) {
            if (texture) texture.anisotropy = 4;
          }
          inject(mat, leaf, billboard);
          depth = inject(new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:mat.map,
            side:mat.side,alphaTest:mat.alphaTest}), leaf, billboard, true);
        }
        parts.push({geometry, mat, depth, triangles:tri(geometry), verts:p.count});
      });
    });
    if (!nodes.size) throw new Error('未识别到 Tree_*_LOD0 节点。请选择 V20 的 Trees.glb。');
    const result = [];
    for (const [name,parts] of nodes) {
      for(let k=0;k<5;k++) if (!parts[k].length) throw new Error(name + ' 缺少 L' + k);
      if (!parts[5].length) warnings.push(name + ' 缺少碰撞体');
      const box = new T.Box3();
      for (const p of parts[0]) box.union(p.geometry.boundingBox);
      const dim = box.getSize(new T.Vector3());
      const center = box.getCenter(new T.Vector3());
      const radius = Math.max(center.distanceTo(box.max), dim.y*0.6);
      const id = name.substring(5).split('_');
      const [zh,latin] = species[id[0].toLowerCase()] || [id[0], name];
      const label = [zh, ...id.slice(1)].join(' ');
      const stats = parts.map(group => ({
        tris:group.reduce((n,part)=>n+part.triangles, 0),
        vertices:group.reduce((n,part)=>n+part.verts, 0),
        batches:group.length
      }));
      result.push({name, label, latin, parts, stats, dim, center, box, radius});
    }
    result.sort((a,b)=>a.name.localeCompare(b.name,'en'));
    for (const w of warnings) console.warn(w);
    return result;
  }

  // A 1-pixel error target at each transition. Relative error fractions are
  // tunable visual starting points, not measured Hausdorff errors.
  const thresholds = [550, 230, 84, 27];
  function levels(px) {
    for (let i=0;i<4;i++) {
      const a = px / thresholds[i];
      if (a >= 1.12) return [i,1];
      if (a > 0.88) return [i, T.MathUtils.smoothstep(a,0.88,1.12)];
    }
    return [4,1];
  }
  function matrix(m,x,z,yaw,scale) {
    m.makeRotationY(yaw);
    m.elements[0]*=scale; m.elements[2]*=scale;
    m.elements[5]*=scale;
    m.elements[8]*=scale; m.elements[10]*=scale;
    return m.setPosition(x,0,z);
  }
  function makeBucket(group, n, scene, lod) {
    const data = new T.InstancedBufferAttribute(new Float32Array(n*4),4);
    data.setUsage(T.DynamicDrawUsage);
    const meshes = group.map(part => {
      // Store geometry attributes once. Only iTreeData + instanceMatrix change.
      const geo = part.geometry;
      geo.setAttribute('iTreeData',data);
      const mesh = new T.InstancedMesh(geo,part.mat,n);
      mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
      mesh.frustumCulled = false; // exact per-instance sphere tests precede submission
      mesh.castShadow = lod < 3;
      mesh.receiveShadow = lod < 3;
      mesh.customDepthMaterial = part.depth;
      mesh.renderOrder = lod === 5 ? 4 : 0;
      // Only the shadow-frustum prefix of each material bucket is submitted to
      // the light pass. The primary pass still sees every visible instance.
      mesh.onBeforeShadow = () => { mesh.count = mesh.userData.lightCount; };
      mesh.onAfterShadow = () => { mesh.count = mesh.userData.viewCount; };
      scene.add(mesh);
      return mesh;
    });
    return {meshes,data,n:0};
  }
  function enqueue(bucket,m,threshold,phase,frame,tint) {
    const idx=bucket.n++;
    bucket.data.setXYZW(idx,threshold,phase,frame,tint);
    for(const mesh of bucket.meshes) mesh.setMatrixAt(idx,m);
  }
  function upload(attribute, size) {
    attribute.clearUpdateRanges();
    attribute.addUpdateRange(0,size);
    attribute.needsUpdate = true;
  }
  function generator(seed) {
    return () => {
      seed = (Math.imul(seed,1664525) + 1013904223)>>>0;
      return seed/4294967296;
    };
  }
  class Field {
    constructor(scene, variants, count) {
      this.scene = scene;
      this.variants = variants;
      this.count = count;
      const random = generator(20261227);
      const tall = this.height = variants.reduce((a,b)=>a+b.dim.y,0)/variants.length;
      const averageWidth = variants.reduce((a,b)=>a+Math.max(b.dim.x,b.dim.z),0)/variants.length;
      const pitch = Math.max(0.52*tall,0.94*averageWidth);
      const width = Math.ceil(Math.sqrt(count));
      this.span = width*pitch;
      this.populate = [];
      const sizes = variants.map(()=>0);
      const offsets = new T.Vector3();
      for(let i=0;i<count;i++) {
        const single = count===1;
        const type = Math.floor(random()*variants.length);
        const x = single ? 0 : (i%width - (width-1)/2 + (random()-0.5)*0.85) * pitch;
        const z = single ? 0 : (Math.floor(i/width)-(width-1)/2+(random()-0.5)*0.85) * pitch;
        const yaw = single ? 0 : TAU * random();
        const scale = single ? 1 : 0.73 + 0.47*random();
        const tint = single ? 0 : (random()-0.5)*0.21;
        const phase = random()*TAU;
        const m = matrix(new T.Matrix4(), x,z,yaw,scale);
        const variant = variants[type];
        offsets.copy(variant.center).applyMatrix4(m);
        // Include wind deflection, adjacent LOD footprint, and rotated billboards.
        const sphere = new T.Sphere(offsets.clone(),variant.radius*scale*1.14);
        this.populate.push({x,z,yaw,scale,tint,phase,type,sphere,m});
        sizes[type]++;
      }
      this.bins = variants.map((v,i)=>v.parts.map((parts,lod)=>
        makeBucket(parts, Math.max(1,sizes[i]),scene,lod)));
      this.lightOrder = new Array(count);
      this.frustum = new T.Frustum();
      this.vp = new T.Matrix4();
      this.cache = new T.Matrix4();
      this.dirty = true;
    }
    destroy() {
      for(const row of this.bins) for(const b of row) for(const mesh of b.meshes) {
        this.scene.remove(mesh);
        mesh.geometry.deleteAttribute('iTreeData');
        mesh.geometry.dispose();
        mesh.dispose();
      }
    }
    update(camera, bufferHeight, forced, collision, lightVolume=null) {
      camera.updateMatrixWorld();
      this.vp.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
      if (!this.dirty && this.cache.equals(this.vp)) return this.stats;
      this.dirty=false;
      this.cache.copy(this.vp);
      this.frustum.setFromProjectionMatrix(this.vp);
      const focal = 0.5*bufferHeight*camera.projectionMatrix.elements[5];
      const temp = new T.Matrix4();
      const view = new T.Vector3();
      const levelsCount=[0,0,0,0,0], triangles=[0,0,0,0,0];
      let visible=0, transitions=0, treeCalls=0, frameIndex=null, screenPixels=null;
      for (const row of this.bins) for(const b of row) { b.n=0; b.lightCount=0; }
      let casters=0, tail=this.count, shadowTris=0, shadowInstances=0;
      for (const item of this.populate) {
        if(!this.frustum.intersectsSphere(item.sphere)) continue;
        const casts=!lightVolume || lightVolume.intersectsSphere(item.sphere);
        this.lightOrder[casts ? casters++ : --tail]=item;
      }
      const viewCount=casters+(this.count-tail);
      for(let pos=0;pos<viewCount;pos++){
        const lit=pos<casters;
        const item=this.lightOrder[lit ? pos : tail+pos-casters];
        visible++;
        const group = this.bins[item.type], v=this.variants[item.type];
        const z = -view.copy(item.sphere.center).applyMatrix4(camera.matrixWorldInverse).z;
        const px = v.dim.y * item.scale * focal / Math.max(camera.near,z);
        if(this.count===1) screenPixels = px;
        const [lod,nearCoverage] = forced>=0 ? [forced,1] : levels(px);
        if (nearCoverage<1) transitions++;
        const last = nearCoverage===1 ? lod : lod+1;
        for(let level=lod;level<=last;level++){
          const gate=level===lod ? nearCoverage : -nearCoverage;
          let frame=0;
          let mat=item.m;
          if(level===4) {
            const angle=Math.atan2(camera.position.x-item.x,camera.position.z-item.z);
            frame=(((angle-item.yaw)/TAU+2)%1)*8;
            if(this.count===1) frameIndex=frame;
            mat=matrix(temp,item.x,item.z,angle,item.scale);
          }
          enqueue(group[level],mat,gate,item.phase,frame,item.tint);
          if (lit && (level<3 || this.count===1)) {
            group[level].lightCount++;
            shadowTris+=v.stats[level].tris;
            shadowInstances++;
          }
          levelsCount[level]++;
          triangles[level]+=v.stats[level].tris;
        }
        if(collision && this.count===1) enqueue(group[5],item.m,1,0,0,0);
      }
      for(const row of this.bins) for(let k=0;k<6;k++){
        const b=row[k];
        if (b.n) upload(b.data,4*b.n);
        for(const mesh of b.meshes) {
          mesh.visible = b.n>0;
          mesh.count=b.n;
          mesh.userData.lightCount=b.lightCount;
          mesh.userData.viewCount=b.n;
          mesh.castShadow=b.lightCount>0;
          mesh.receiveShadow=k<3 || (this.count===1 && k<4);
          if(b.n) {
            upload(mesh.instanceMatrix,16*b.n);
            if(k<5) treeCalls++;
          }
        }
      }
      return this.stats = {visible,transitions,levels:levelsCount,triangles,treeCalls,shadowTris,shadowInstances,
        treeTris:triangles.reduce((a,b)=>a+b,0),frameIndex,screenPixels};
    }
  }
  return { uniforms, parse, Field, levels, thresholds };
})(window.V20Lib);
