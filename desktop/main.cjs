const {app,BrowserWindow,dialog,shell}=require('electron');
const {spawn}=require('node:child_process');const path=require('node:path');
const {workerCommand,allowedNavigation}=require('./runtime.cjs');
let window;
const base='http://127.0.0.1:8765';
async function ready(){
 let response;
 try{response=await fetch(base+'/api/health',{signal:AbortSignal.timeout(1500)});}catch{return false;}
 const data=await response.json().catch(()=>({}));
 if(!response.ok||data.application!=='onq-library'||data.protocol!==2||data.version!==app.getVersion())throw Error('An older or incompatible worker is already running. Wait for its sync to finish, stop it with stop-worker.ps1, then reopen onQ Library. Your library is preserved.');
 return true;
}
async function launch(){
 if(!await ready()){
  const c=workerCommand(app.isPackaged,process.resourcesPath,path.resolve(__dirname,'..'));
  const child=spawn(c.file,c.args,{cwd:c.cwd,windowsHide:true,detached:true,stdio:'ignore'});
  child.on('error',e=>dialog.showErrorBox('Cannot start onQ Library',e.message));child.unref();
 }
 for(let i=0;i<90;i++){if(await ready())break;if(i===89)throw Error('The local worker did not become ready. See %LOCALAPPDATA%\\onQ Library\\service.log.');await new Promise(r=>setTimeout(r,1000));}
 window=new BrowserWindow({width:1400,height:950,minWidth:850,minHeight:640,backgroundColor:'#ffffff',title:'onQ Library',autoHideMenuBar:true,webPreferences:{nodeIntegration:false,contextIsolation:true,sandbox:true}});
 window.webContents.setWindowOpenHandler(({url})=>{if(url.startsWith('https://'))shell.openExternal(url);return{action:'deny'};});
 window.webContents.on('will-navigate',(event,url)=>{if(!allowedNavigation(url))event.preventDefault();});
 await window.loadURL(base);window.on('closed',()=>{window=null;});
}
if(!app.requestSingleInstanceLock())app.quit();
else{
 app.on('second-instance',()=>{if(window){if(window.isMinimized())window.restore();window.focus();}});
 app.whenReady().then(()=>launch()).catch(e=>{dialog.showErrorBox('onQ Library could not open',e.message);app.quit();});
 app.on('window-all-closed',()=>app.quit());
}
