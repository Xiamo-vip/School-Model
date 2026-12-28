/* Lake East · static game asset, Three.js r180. No Blender or server-side dependency. */
'use strict';
window.LakeRuntime = ((T) => {
  const keys = ['tree','shrub','meadow','sward'];
  const byView = ['Ref2','Ref1','Lake','Bed','Grove','Overview'];
  const defaults = {Ref2:26.9,Ref1:3.65,Lake:10.1,Bed:2.5,Grove:19.4,Overview:77};
  const modes = {
    eco:      {shadow:1536,px:1250000,dpr:1,  hz:30, shadowHz:10, herbs:false},
    balanced: {shadow:3072,px:2260000,dpr:1.5,hz:60, shadowHz:20, herbs:true},
    fine:     {shadow:4096,px:3840000,dpr:2,  hz:72, shadowHz:30, herbs:true}
  };
  const uniforms = {
    lakeTime:{value:0}, lakeStrength:{value:0.75}, lakeAO:{value:null}
  };
  const tri = mesh => (mesh.geometry.index?.count ?? mesh.geometry.attributes.position.count)/3;
  const layerOf = name => /^Tree_/.test(name) ? 'tree' : /^Shrub_/.test(name) ? 'shrub' :
    /^Meadow_Sward_/.test(name) ? 'sward' : /^Meadow_/.test(name) ? 'meadow' : null;
  const empty = () => Object.fromEntries(keys.map(k=>[k,0]));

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
  // Both passes use the same deformation, with the original herb/shrub
  // branch kept separate. Squared column lengths undo non-uniform TRS.
  const bend = `
    vec4 wLake = clamp(_wind, 0., 1.);
    mat3 trsLake = mat3(instanceMatrix);
    vec3 posLake = trsLake * transformed;
    vec3 normLake = vec3(dot(trsLake[0],trsLake[0]),dot(trsLake[1],trsLake[1]),dot(trsLake[2],trsLake[2]));
    #ifdef LAKE_TREE
      vec3 baseLake = (modelMatrix * instanceMatrix[3]).xyz;
      float rootLake = dot(baseLake.xz,vec2(.61,.77));
      vec3 offLake = v20TreeDelta(posLake, wLake, lakeTime, rootLake, baseLake, lakeStrength);
      transformed += (transpose(trsLake)*offLake) / max(normLake,vec3(.00001));
    #else
      vec3 baseLake = instanceMatrix[3].xyz;
      float yLake = max(0., transformed.y * length(trsLake[1]));
      float phaseLake = wLake.w * 6.2831853;
      float angleLake = dot((baseLake+posLake).xz,vec2(.63,-.44));
      float timeLake = lakeTime;
      float anchorLake = smoothstep(.006,.053,yLake);
      float gustLake = .73+.27*sin(.88*timeLake-angleLake*.45);
      float trunkLake = wLake.r*min(.048,yLake*.106)*(.42+sin(2.55*timeLake-angleLake));
      float twigLake = wLake.g*min(.014,yLake*.063)*sin(4.2*timeLake-angleLake+phaseLake);
      float tipLake = wLake.b*min(.006,yLake*.024)*sin(12.2*timeLake+phaseLake*3.+angleLake);
      vec3 offLake = vec3(trunkLake+twigLake+tipLake,.14*twigLake-.27*tipLake,
                          -.47*trunkLake+.32*twigLake-.65*tipLake);
      transformed += (transpose(trsLake)*offLake) * (anchorLake*gustLake*lakeStrength) / max(normLake,vec3(.00001));
    #endif
  `;
  // A small mask-coverage correction only on the minified foliage atlas.
  const mask = `
    #if defined(USE_MAP) && defined(USE_ALPHATEST)
      vec2 texelsLake=vec2(textureSize(map,0));
      float spanLake=max(length(dFdx(vMapUv)*texelsLake),length(dFdy(vMapUv)*texelsLake));
      diffuseColor.a=min(1., diffuseColor.a*(1.+.34*smoothstep(2.,19.,spanLake)));
    #endif
  `;
  const scatter = `
    #if NUM_DIR_LIGHTS > 0
      outgoingLight+=.074*diffuseColor.rgb;
      float backLake=max(0.,-dot(normal,directLight.direction));
      float lobeLake=pow(max(0.,dot(-directLight.direction,normalize(vViewPosition))),3.);
      outgoingLight+=diffuseColor.rgb*vec3(1.08,1.02,.76)*directLight.color*backLake*(.097+.12*lobeLake);
    #endif
  `;
  function patchPlant(mat, tree, leaf, shadow) {
    mat.customProgramCacheKey=()=>['V20.Lake.W2',tree,leaf,shadow].join(':');
    mat.onBeforeCompile = shader => {
      shader.uniforms.lakeTime = uniforms.lakeTime;
      shader.uniforms.lakeStrength = uniforms.lakeStrength;
      shader.vertexShader = (tree?'#define LAKE_TREE\n'+treeMotion:'') +
        'attribute vec4 _wind;\nuniform float lakeTime,lakeStrength;\n' +
        shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n'+bend);
      if (mat.alphaTest>0) shader.fragmentShader=shader.fragmentShader.replace(
        '#include <alphatest_fragment>',mask+'\n#include <alphatest_fragment>');
      if (!shadow && leaf && mat.isMeshStandardMaterial) shader.fragmentShader=shader.fragmentShader.replace(
        '#include <opaque_fragment>',scatter+'\n#include <opaque_fragment>');
    };
    return mat;
  }
  // World-space finish for the originally flat Paving/Brick/Asphalt surfaces.
  // Modulation is neutral and footprint-filtered. It never changes geometry.
  function patchStone(mat, kind) {
    const flags=kind==='Ground_Asphalt'?'#define LAKE_ASPHALT\n':
      kind==='Ground_Brick'?'#define LAKE_BRICK\n':'';
    mat.customProgramCacheKey=()=> 'V20.Lake.Stone.'+kind;
    mat.onBeforeCompile=shader=>{
      shader.vertexShader='varying vec2 vStone;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        vStone=(modelMatrix*vec4(transformed,1.)).xz;
      `);
      shader.fragmentShader=flags+`
        varying vec2 vStone;
        float fleck(vec2 p){
          vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));q+=dot(q,q.yzx+33.33);
          return fract((q.x+q.y)*q.z);
        }
        float grit(vec2 p){
          vec2 i=floor(p),f=fract(p);
          f=f*f*(3.-2.*f);
          return mix(mix(fleck(i),fleck(i+vec2(1,0)),f.x),
                     mix(fleck(i+vec2(0,1)),fleck(i+1.),f.x),f.y);
        }
      `+shader.fragmentShader.replace('#include <map_fragment>',`
        #include <map_fragment>
        vec2 stonePos=mat2(.944,-.33,.33,.944)*vStone;
        float fp=length(fwidth(stonePos));
        float mottling=(grit(stonePos*1.7)-.5)*.042+(grit(stonePos*7.)-.5)*.045*(1.-smoothstep(.04,.18,fp));
        float grain=(grit(stonePos*63.)-.5)*(1.-smoothstep(.012,.054,fp));
        #if defined(LAKE_ASPHALT)
          diffuseColor.rgb*=1.+1.68*mottling+.31*grain;
        #else
          #ifdef LAKE_BRICK
            vec2 unit=vec2(.27,.14);
          #else
            vec2 unit=vec2(.68,.39);
          #endif
          vec2 tile=stonePos/unit;
          vec2 width=max(fwidth(tile),vec2(.002));
          tile.x+=.5*mod(floor(tile.y),2.);
          vec2 edge=abs(fract(tile+.5)-.5);
          vec2 mortar=vec2(1.)-smoothstep(.004/unit-.5*width,.004/unit+.5*width,edge);
          float line=max(mortar.x,mortar.y)*(1.-smoothstep(.025,.12,fp));
          float variation=(fleck(floor(tile))-.5)*(1.-smoothstep(.12,.45,max(width.x,width.y)));
          diffuseColor.rgb*=1.+.087*variation-.235*line+mottling+.14*grain;
        #endif
      `);
    };
  }
  function patchSoil(mat) {
    mat.customProgramCacheKey=()=> 'V20.Lake.Soil';
    mat.onBeforeCompile=shader=>{
      shader.uniforms.lakeAO=uniforms.lakeAO;
      shader.vertexShader='varying vec2 vGround;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        vGround=(modelMatrix*vec4(transformed,1.)).xz/vec2(56.,-60.)+.5;
      `);
      shader.fragmentShader='varying vec2 vGround;uniform sampler2D lakeAO;\n'+shader.fragmentShader.replace(
        '#include <aomap_fragment>',`
        #include <aomap_fragment>
        float rootAO=texture2D(lakeAO,vGround).r;
        reflectedLight.indirectDiffuse*=rootAO;
        reflectedLight.directDiffuse*=mix(1.,rootAO,.47);
      `);
    };
  }
  // Root-contact approximation on the existing ground only. These are not
  // additional GLB instances. Re-stamp only when a vegetation layer toggles.
  function contactTexture() {
    const tile=document.createElement('canvas');
    tile.width=tile.height=96;
    const c=tile.getContext('2d');
    const g=c.createRadialGradient(48,48,0,48,48,48);
    g.addColorStop(0,'#000');g.addColorStop(.37,'rgba(0,0,0,.54)');g.addColorStop(1,'rgba(0,0,0,0)');
    c.fillStyle=g;c.fillRect(0,0,96,96);
    const atlas=document.createElement('canvas');atlas.width=atlas.height=1024;
    const ctx=atlas.getContext('2d');
    const tex=uniforms.lakeAO.value=new T.CanvasTexture(atlas);
    return (buckets,enabled)=>{
      ctx.globalAlpha=1;ctx.fillStyle='#fff';ctx.fillRect(0,0,1024,1024);
      for (const b of buckets) {
        if (!enabled[b.kind] || b.kind==='sward') continue;
        const tree=b.kind==='tree', shrub=b.kind==='shrub';
        ctx.globalAlpha=tree?.46:shrub?.31:.24;
        for (const s of b.items) {
          const rx=s.radius*1024/56,ry=s.radius*1024/60;
          ctx.drawImage(tile,512+s.x*1024/56-rx,512+s.z*1024/60-ry,rx*2,ry*2);
        }
      }
      tex.needsUpdate=true;
    };
  }
  function makeBucket(parent, parts, kind, mats) {
    const name=parent.name;
    const count=parts[0].count;
    if (!count || parts.some(p=>p.count!==count)) throw new Error('实例数量不一致：'+name);
    if (parent.userData.Hanjiang_count != null && count!==parent.userData.Hanjiang_count)
      throw new Error('种植记录计数有误：'+name);
    const tree=kind==='tree';
    const matrix=parts[0].instanceMatrix.setUsage(T.DynamicDrawUsage);
    const source=matrix.array.slice();
    const box=new T.Box3();
    const b={name,count,kind,parts,source,matrix,items:[],view:0,casters:0,
      order:new Uint32Array(count),tris:parts.reduce((v,p)=>v+tri(p),0)};
    for (const p of parts) {
      const geo=p.geometry, w=geo.attributes._wind, colors=geo.attributes.color;
      if (!w || w.itemSize!==4 || w.count!==geo.attributes.position.count)
        throw new Error('需要顶点 _WIND VEC4：'+name);
      if (p.instanceColor) throw new Error('此页对应三个实例属性的 V20 LakeEast.glb，请选择正式版本。');
      if (Array.isArray(p.material)) throw new Error('非标准 glTF 材质分组：'+name);
      geo.computeBoundingBox();
      box.union(geo.boundingBox);
      const src=p.material;
      const leaf=src.alphaTest>0 || (src.side===T.DoubleSide && !/bark|stem/i.test(src.name));
      const key=[src.uuid,tree,!!colors].join(':');
      if (!mats.has(key)) {
        const mat=src.clone();
        mat.vertexColors=!!colors;
        mat.depthWrite=true;
        mat.transparent=false;
        if(leaf)mat.side=T.DoubleSide;
        for (const tx of [mat.map,mat.normalMap,mat.roughnessMap,mat.aoMap]) if(tx) tx.anisotropy=4;
        const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:mat.map,
          side:mat.side,alphaTest:mat.alphaTest});
        mats.set(key,[patchPlant(mat,tree,leaf,false),patchPlant(depth,tree,leaf,true)]);
      }
      [p.material,p.customDepthMaterial]=mats.get(key);
      p.instanceMatrix=matrix;
      p.frustumCulled=false;
      p.receiveShadow=true;
      // Main frustum occupies [0, view); off-camera shadow casters append
      // at [view, casters) so out-of-view trees still shade nearby ground.
      p.onBeforeShadow=()=>{p.count=b.casters;};
      p.onAfterShadow=()=>{p.count=b.view;};
    }
    const ball=box.getBoundingSphere(new T.Sphere());
    const width=box.getSize(new T.Vector3());
    const tr=new T.Matrix4();
    for (let i=0;i<count;i++) {
      tr.fromArray(source,i*16).premultiply(parts[0].matrixWorld);
      const sphere=ball.clone().applyMatrix4(tr);
      sphere.radius+=tree?.48:.14;
      const r=Math.max(width.x,width.z)*tr.getMaxScaleOnAxis();
      const radius=tree?Math.min(1.2,r*.18):Math.max(.09,r*(kind==='shrub'?.54:.43));
      b.items.push({sphere,x:tr.elements[12],z:tr.elements[14],radius});
    }
    return b;
  }
  function parse(gltf) {
    const root=gltf.scene;
    if (!root || !gltf.parser.json.extensionsUsed?.includes('EXT_mesh_gpu_instancing'))
      throw new Error('请打开上一级 Game 目录的 LakeEast.glb，而非单株资产库。');
    root.updateMatrixWorld(true);
    const buckets=[],ground=[],cameras={},mats=new Map();
    const counts=empty();
    let triangles=0, sections=0, windSections=0, colorSections=0;
    // GLTFLoader creates a Group for multi-primitive nodes. Count a node
    // exactly once even if bark and leaves are separate instanced draws.
    for (const node of root.children) {
      if(node.isPerspectiveCamera){cameras[node.name]=node;continue;}
      const kind=layerOf(node.name);
      if(kind) {
        const parts=[];
        node.traverse(p=>{if(p.isInstancedMesh)parts.push(p);});
        if (!parts.length) throw new Error('未解析出 GPU 实例：'+node.name);
        const b=makeBucket(node,parts,kind,mats);
        buckets.push(b);counts[kind]+=b.count;
        triangles+=b.count*b.tris; sections+=parts.length;
        for (const p of parts) {
          if(p.geometry.attributes._wind)windSections++;
          if(p.geometry.attributes.color)colorSections++;
        }
      } else {
        node.traverse(p=>{
          if(!p.isMesh)return;
          p.receiveShadow=true;
          if(p.material.map)p.material.map.anisotropy=8;
          if(p.name==='Ground_Sward')patchSoil(p.material);
          if(/^Ground_(Paving|Brick|Asphalt)$/.test(p.name))patchStone(p.material,p.name);
          ground.push(p);
        });
      }
    }
    if (!buckets.length || !ground.length || !byView.every(k=>cameras[k])) throw new Error('缺少湖东样区、地表或参考机位。');
    const totals={
      roots:counts.tree+counts.meadow+counts.shrub,instances:counts.tree+counts.meadow+counts.shrub+counts.sward,
      groups:buckets.length,sections,windSections,colorSections,counts,triangles,
      groundSections:ground.length,groundTriangles:ground.reduce((v,p)=>v+tri(p),0),
      cameras:Object.keys(cameras),materials:mats.size
    };
    return {root,cameras,buckets,ground,totals};
  }
  class Field {
    constructor(gltf) {
      Object.assign(this,parse(gltf));
      this.vp=new T.Matrix4();this.cache=new T.Matrix4();this.frustum=new T.Frustum();
      this.rebuildContacts=contactTexture();
      this.layout='';
    }
    update(camera,enabled,mode) {
      camera.updateMatrixWorld(true);
      this.vp.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
      const layout=keys.map(k=>+enabled[k]).join('');
      const changed=this.layout!==layout;
      if(!changed && this.mode===mode && this.cache.equals(this.vp)) return false;
      if(changed)this.rebuildContacts(this.buckets,enabled);
      this.cache.copy(this.vp);this.frustum.setFromProjectionMatrix(this.vp);
      this.layout=layout;this.mode=mode;
      let visible=0,batches=0,vegetationCalls=0,vegetationTris=0,casts=0,castCalls=0,castTris=0;
      const layers=empty();
      for (const b of this.buckets) {
        const show=enabled[b.kind];
        const shadow=show&&(b.kind==='tree'||b.kind==='shrub'||(modes[mode].herbs&&b.kind==='meadow'&&!/^Meadow_Cynodon/.test(b.name)));
        let n=0,tail=b.count;
        if(show)for(let i=0;i<b.count;i++) {
          if (this.frustum.intersectsSphere(b.items[i].sphere)) b.order[n++]=i;
          else if(shadow)b.order[--tail]=i;
        }
        b.view=n;
        b.casters=shadow?b.count:0;
        const sent=Math.max(n,b.casters);
        if(sent) {
          const output=b.matrix.array;
          for(let i=0;i<sent;i++) {
            const j=b.order[i]*16;
            for(let k=0;k<16;k++)output[i*16+k]=b.source[j+k];
          }
          b.matrix.clearUpdateRanges();b.matrix.addUpdateRange(0,sent*16);b.matrix.needsUpdate=true;
        }
        for (const p of b.parts) {
          p.visible=sent>0;p.count=n;p.castShadow=shadow;
        }
        if(n) {
          visible+=n;layers[b.kind]+=n;batches++;
          vegetationTris+=b.tris*n;vegetationCalls+=b.parts.length;
        }
        if(shadow) {
          casts+=b.count;castCalls+=b.parts.length;castTris+=b.tris*b.count;
        }
      }
      this.stats={visible,layers,batches,vegetationCalls,vegetationTris,casts,castCalls,castTris};
      return true;
    }
  }
  return {Field,parse,byView,defaults,keys,uniforms,modes};
})(window.V20Lib);
