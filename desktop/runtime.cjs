const path=require('node:path');
function workerCommand(packaged,resources,project){
 return packaged?{file:path.join(resources,'worker','onq-worker.exe'),args:[],cwd:path.join(resources,'worker')}:
 {file:path.join(project,'.venv','Scripts','python.exe'),args:[path.join(project,'launch.py')],cwd:project};
}
function allowedNavigation(url){try{const u=new URL(url);return u.origin==='http://127.0.0.1:8765';}catch{return false;}}
module.exports={workerCommand,allowedNavigation};
