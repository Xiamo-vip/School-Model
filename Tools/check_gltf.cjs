/* Optional independent check. Install Khronos gltf-validator in a scratch directory or set NODE_PATH. */
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const V=path.resolve(__dirname,'..');
const validator=require(require.resolve('gltf-validator',{paths:[__dirname,path.join(V,'../work/v20/validate')]}));
const reports=path.join(V,'Reports');fs.mkdirSync(reports,{recursive:true});
async function check(f){
 if(!/^[A-Za-z0-9_]+\.(?:glb|gltf)$/.test(f))throw new Error('Unexpected filename');
 const game=path.join(V,'Game'), bytes=fs.readFileSync(path.join(game,f));
 const data=await validator.validateBytes(new Uint8Array(bytes),{uri:f,maxIssues:10000,
 externalResourceFunction:async function(uri) {
   const file=path.resolve(game,decodeURIComponent(uri));
   if (!file.startsWith(V+path.sep)) throw new Error('resource is not part of the delivery');
   return new Uint8Array(fs.readFileSync(file));
 }});
 const issues=data.issues, groups={};
 for (const m of issues.messages) {
   let g=(groups[m.code]??={total:0,example:m});g.total++;
 }
 const sha=crypto.createHash('sha256').update(bytes).digest('hex');
 console.log(f,validator.version(),issues.numErrors,issues.numWarnings,issues.numInfos,issues.numHints,issues.truncated);
 console.log(JSON.stringify(groups).slice(0,1100));
 const output=path.join(reports,f.replace(/\./g,'_')+'_Khronos.json');
 const info={sha256:sha,...data,issues:{...issues,messages:undefined,byCode:groups}};
 fs.writeFileSync(output,JSON.stringify(info,null,1));
 if(issues.numErrors || issues.truncated) process.exitCode=2;
}
(async()=>{for(const file of process.argv.slice(2))await check(file)})().catch(e=>{console.error(e);process.exitCode=3});
