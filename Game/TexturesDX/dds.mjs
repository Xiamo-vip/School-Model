/* Hanjiang V20 | DX10 DDS 2D + layered 2D textures. No dependencies.
 * The input is one ArrayBuffer or Uint8Array. Caller owns the returned texture.
 * No global loader, no requests, no changes to unpack state. Src block order is layer, then mip.
 */
export function describeDDS(input) {
  const src=input instanceof Uint8Array ? input : new Uint8Array(input);
  if(src.length<148)throw Error('Truncated DDS');
  const h=new DataView(src.buffer,src.byteOffset,148);
  const u=at=>h.getUint32(at,true);
  if(u(0)!==0x20534444 || u(4)!==124 || u(76)!==32 || u(84)!==0x30315844 ||
      u(132)!==3 || u(136)!==0 || u(24)!==0)throw Error('Expected 2D DDS with DX10 header');
  const width=u(16),height=u(12),mips=u(28),format=u(128),layers=u(140);
  if(width!==height || width<4 || width>16384 || width&(width-1) ||
      mips!==1+Math.log2(width)||layers<1||layers>2048||![83,98,99].includes(format))
    throw Error('Invalid DX10 texture dimensions/format');
  const levels=[];let stride=0;
  for(let i=0;i<mips;i++) {
    const n=width>>i,bytes=Math.max(1,Math.ceil(n/4))**2*16;
    levels.push({width:n,bytes,offset:stride});stride+=bytes;
  }
  if(src.length!==148+stride*layers||u(20)!==levels[0].bytes)throw Error('Bad block count');
  return {src,width,height,mips,format,layers,stride,levels,payload:stride*layers};
}
export function uploadDDS(gl,bytes,repeat=false) {
  const t=describeDDS(bytes),array=t.layers>1;
  const ext=gl.getExtension(t.format===83?'EXT_texture_compression_rgtc':'EXT_texture_compression_bptc');
  if(!ext)throw Error('BC5/BC7 unavailable; use original GLB textures');
  if(array&&t.layers>gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS))throw Error('Too many layers');
  if(gl.getParameter(gl.PIXEL_UNPACK_BUFFER_BINDING))throw Error('Unbind pixel unpack buffer first');
  const internal=t.format===83?ext.COMPRESSED_RED_GREEN_RGTC2_EXT:
      t.format===99?ext.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:ext.COMPRESSED_RGBA_BPTC_UNORM_EXT;
  const target=array?gl.TEXTURE_2D_ARRAY:gl.TEXTURE_2D;
  const before=gl.getParameter(array?gl.TEXTURE_BINDING_2D_ARRAY:gl.TEXTURE_BINDING_2D);
  const texture=gl.createTexture();
  if(!texture||!internal)throw Error('Texture creation/extension failed');
  try {
    gl.bindTexture(target,texture);
    // Reorder one mip at a time. Passing layers separately avoids a full-size staging buffer.
    for(let i=0;i<t.mips;i++){
      const {width:n,offset,bytes:len}=t.levels[i];
      if(array){
        for(let j=0;j<t.layers;j++){
          const s=148+j*t.stride+offset;
          const block=t.src.subarray(s,s+len);
          if(j===0){
            if(i===0)gl.texStorage3D(target,t.mips,internal,t.width,t.height,t.layers);
          }
          gl.compressedTexSubImage3D(target,i,0,0,j,n,n,1,internal,block);
        }
      }else{
        gl.compressedTexImage2D(target,i,internal,n,n,0,t.src.subarray(148+offset,148+offset+len));
      }
      const code=gl.getError();
      if(code!==gl.NO_ERROR)throw Error('DDS mip '+i+', format '+t.format+', GL error '+code);
    }
    const wrap=repeat&&!array?gl.REPEAT:gl.CLAMP_TO_EDGE;
    gl.texParameteri(target,gl.TEXTURE_WRAP_S,wrap);
    gl.texParameteri(target,gl.TEXTURE_WRAP_T,wrap);
    gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(target,gl.TEXTURE_MAX_LEVEL,t.mips-1);
    if(array)gl.texParameterf(target,gl.TEXTURE_MAX_LOD,6);
    return {texture,target,width:t.width,mips:t.mips,layers:t.layers,format:t.format,payload:t.payload};
  } catch(e) {gl.deleteTexture(texture);throw e;}
  finally {gl.bindTexture(target,before);}
}
