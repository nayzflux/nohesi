import { spawn, execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { stat } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { fetchTcl, tclHandler, transitConfig } from './tcl.mjs'

// A separate per-user Windows credential takes precedence over tui_map.
// Passwords never go in arguments, the game directory or the browser.
const win=process.platform==='win32'
const privateFile=win && process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA,'RhoneRush','tcl.xml')
const powershell=win && join(process.env.SystemRoot,'System32','WindowsPowerShell','v1.0','powershell.exe')
const setup="$ErrorActionPreference='Stop'; $path=Join-Path $env:LOCALAPPDATA 'RhoneRush\\tcl.xml'; "
function configure(){
  if(!privateFile)throw Error('Configuration automatique disponible sous Windows.')
  execFileSync(powershell,['-NoProfile','-Command',setup+[
    "$name=Read-Host 'Identifiant Open Data Grand Lyon'",
    "if([string]::IsNullOrWhiteSpace($name)){throw 'Identifiant vide'}",
    "$password=Read-Host 'Mot de passe' -AsSecureString",
    "if(!$password.Length){throw 'Mot de passe vide'}",
    "New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null",
    "[PSCredential]::new($name,$password) | Export-Clixml -LiteralPath $path"
  ].join('; ')],{stdio:'inherit'})
  console.log('Compte enregistré pour cet utilisateur Windows. Relance le jeu pour vérifier la connexion.')
}
function readAccount(){
  // Output is consumed solely by this process. Do not log stdout or errors.
  const text=execFileSync(powershell,['-NoProfile','-NonInteractive','-Command',setup+[
    '[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)',
    '$cred=Import-Clixml -LiteralPath $path',
    '@{username=$cred.UserName;password=$cred.GetNetworkCredential().Password} | ConvertTo-Json -Compress'
  ].join('; ')],{encoding:'utf8',windowsHide:true,stdio:['ignore','pipe','ignore'],timeout:10000})
  return JSON.parse(text)
}

export function localFeed(){
  let state,account
  if(privateFile && existsSync(privateFile)){
    try { account=readAccount() } catch {
      console.warn('Compte TCL illisible. Lance Configurer TCL.cmd pour le saisir à nouveau.')
      return
    }
  }else if(!existsSync(transitConfig))return
  return tclHandler({frame:async()=>{
    try {
      const data=await fetchTcl(account)
      if(state!=='ok')console.log('TCL connecté · '+data.vehicles.length+' véhicules reçus.')
      state='ok'
      return data
    }catch{
      if(state!=='down')console.warn('Direct TCL indisponible. Vérifie la connexion et les droits du compte. Nouvel essai automatique.')
      state='down'
      throw Error('TCL indisponible')
    }
  }})
}

export async function listenLocal(server,port){
  const host='127.0.0.1'
  function listen(value){
    return new Promise((resolve,reject)=>{
      function fail(error){server.off('listening',ready);reject(error)}
      function ready(){server.off('error',fail);resolve()}
      server.once('error',fail).once('listening',ready).listen(value,host)
    })
  }
  try{await listen(port)}catch(error){
    if(!port||error.code!=='EADDRINUSE')throw error
    await listen(0)
  }
  return 'http://'+host+':'+server.address().port+'/'
}

export async function startLocal(createGameServer,load,args=process.argv.slice(2)){
  if(args.includes('--configure-tcl'))return configure()
  const directory=fileURLToPath(new URL('../dist/',import.meta.url))
  await stat(join(directory,'index.html'))
  const localTransit=args.includes('--no-tcl')?undefined:localFeed()
  const server=createGameServer({load,directory,localTransit})
  const port=Number(args.find(arg=>arg.startsWith('--port='))?.slice(7)??4178)
  const url=await listenLocal(server,port)+(localTransit?'?tcl=1':'')
  console.log('Rhône Rush · '+url)
  if(!localTransit)console.log('Horaires intégrés. Pour le direct, lance Configurer TCL.cmd puis relance le jeu.')
  console.log('Laisse cette fenêtre ouverte pendant la partie. Ctrl+C pour arrêter le serveur.')
  if(win&&args.includes('--open')){
    const browser=spawn(join(process.env.SystemRoot,'System32','rundll32.exe'),['url.dll,FileProtocolHandler',url],
      {stdio:'ignore',windowsHide:true})
    browser.on('error',()=>console.warn('Ouvre le lien affiché ci-dessus dans ton navigateur.'))
    browser.unref()
  }
}
