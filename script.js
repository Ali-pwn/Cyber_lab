(()=>{'use strict';
const CONFIG=Object.freeze({brand:'USP CYBER LAB',logo:'logo.png'});
const $=s=>document.querySelector(s);
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const norm=s=>String(s||'').toLowerCase().trim().replace(/\s+/g,' ');
const b64=s=>atob(s);

let S={ok:{},hint:{}};
try{const r=JSON.parse(localStorage.getItem('amr')||'{}');if(r&&typeof r.ok==='object'&&typeof r.hint==='object')S=r}catch(e){}
const save=()=>{try{localStorage.setItem('amr',JSON.stringify(S))}catch(e){}};
const getUser=()=>$('#player').value.trim();

const TASKS=[
{id:'t1',name:'Footprinting & OSINT',tag:'Recon',
 intro:'Target: Nexora Labs (fictional). Collect public information only, then answer. Real OSINT is legal only on public data and authorised targets.',
 ev:[['WHOIS nexora-labs.example',`Registrar: NameSnap\nCreated: 2019-03-14\nRegistrant Org: Nexora Labs\nAdmin Email: it-admin@nexora-labs.example`],
 ['DNS and certificate transparency',`www    A    203.0.113.10\nmail   MX   mail.nexora-labs.example\n@      TXT  "v=spf1 include:_spf.mailhub.example ~all"\ncert log: staging.nexora-labs.example, dev-vpn.nexora-labs.example`],
 ['Social post',`Sara Khan, SysAdmin at Nexora Labs\n"Moved our remote access to the new dev box today. Password pattern is still city+year, I know, I know. #Lahore2024"`],
 ['Job listing',`Nexora Labs is hiring a Network Engineer.\nRequired: Fortinet FortiGate 60F, Windows Server 2016, Active Directory.`]],
 qs:[['t1q1','Which subdomain looks like an exposed remote-access endpoint?','Look at the certificate transparency list.'],
     ['t1q2','Full name of the sysadmin?','Check the social post.'],
     ['t1q3','Which firewall model does the company run?','The job listing leaks tech stack.'],
     ['t1q4','In which year was the domain registered?','WHOIS.']]},
{id:'t2',name:'Attack: Web Login Lab',tag:'Offence',
 intro:'This simulated login sends your input to the Flask backend (/api/sqli). Bypass authentication as admin to get the flag, then switch to Patched mode and see why it stops.',
 tool:'sqli',
 qs:[['t2q1','Submit the flag you obtained.','Try closing the quote in the username field and making the condition always true.'],
     ['t2q2','Which coding technique prevents this attack? (two words)','Query structure and data are sent separately.']]},
{id:'t3',name:'Defense: SOC Log Hunt',tag:'Defence',
 intro:'Server srv1 shows real-time simulated SSH activity. Use the terminal: logs, grep <text>, block <ip>, pulse, clear, help.',
 tool:'soc',
 qs:[['t3q1','Attacker IP address?','grep "Failed" and look for the IP that repeats.'],
     ['t3q2','Which account was targeted?','Same lines, see "for ___ from".'],
     ['t3q3','Block the attacker in the terminal and submit the flag.','Command: block <ip>']]},
{id:'t4',name:'Cryptography Decoder',tag:'Crypto',
 intro:'Three captured strings. Decode them. The built-in tool helps, or use your own.',
 tool:'dec',
 ev:[['Capture A (Base64)','dGhlIGtleSBpcyBzZW50aW5lbA=='],['Capture B (ROT13)','Frphevgl vf n cebprff'],['Capture C (Hex)','6d6f6e69746f72']],
 qs:[['t4q1','Capture A: what is the key (last word)?','Base64 decode.'],['t4q2','Capture B: last word of the decoded sentence?','Shift every letter by 13.'],['t4q3','Capture C: decoded word?','Hex bytes to ASCII.']]},
{id:'t5',name:'Phishing & Email Forensics',tag:'Forensics',
 intro:'A user reported this email. Inspect the headers and link like an analyst.',
 ev:[['Headers',`From: "PayPal Support" <service@paypa1-secure.example>\nReturn-Path: <bounce@mailer-x9.example>\nReceived: from mailer-x9.example (unknown [192.0.2.77]) by mx.victim.example\nReceived-SPF: fail (192.0.2.77 is not permitted sender)\nSubject: Urgent: your account is limited`],
 ['Body link',`Displayed text: https://www.paypal.com/verify\nReal href:      http://login-verify.paypa1-secure.example/signin`]],
 qs:[['t5q1','Originating IP address of the sender?','Look at the Received line.'],['t5q2','SPF result (one word)?','Received-SPF header.'],['t5q3','Registered domain of the real link (no subdomain)?','Everything after login-verify.'],['t5q4','Which character replaces the letter "l" in the fake domain?','Read paypa_-secure carefully.']]}
];

const COL={t1:'#34d399',t2:'#ff4d5e',t3:'#4da3ff',t4:'#f5b83d',t5:'#a78bfa'};
let cur=0;
const total=TASKS.reduce((a,t)=>a+t.qs.length,0);
function score(){return Object.values(S.ok).reduce((a,b)=>a+(+b||0),0)}
function rank(){const p=score()/(total*100);return p>=1?'Elite':p>=.6?'Operator':p>=.25?'Analyst':'Rookie'}
function head(){const s=$('#score');s.textContent=`${score()} / ${total*100}`;s.append(el('small',null,'Rank: '+rank()))}
function nav(){const n=$('#nav');n.textContent='';TASKS.forEach((t,i)=>{const d=t.qs.filter(q=>S.ok[q[0]]).length;const b=el('button',null,(i+1)+'. '+t.name);b.append(el('small',null,`${t.tag} · ${d}/${t.qs.length} solved`));b.setAttribute('aria-current',i===cur);b.style.borderLeft='4px solid '+COL[t.id];b.onclick=()=>{cur=i;draw()};n.append(b)})}

function question(q){
 const [id,txt,hint]=q;const c=el('div','card q'+(S.ok[id]?' done':''));
 c.append(el('div',null,txt));
 const row=el('div','row'),inp=el('input');inp.type='text';inp.autocomplete='off';inp.maxLength=120;inp.setAttribute('aria-label',txt);
 const go=el('button',null,'Check'),hb=el('button','g','Hint (-30 pts)'),m=el('div','msg'),h=el('div','hint');
 if(S.hint[id])h.textContent='Hint: '+hint;
 if(S.ok[id]){inp.disabled=go.disabled=true;m.textContent='Solved: +'+S.ok[id]+' pts';m.className='msg ok'}
 hb.onclick=()=>{S.hint[id]=1;save();h.textContent='Hint: '+hint};
 const chk=async()=>{
  const v=inp.value;if(!v.trim())return;
  go.disabled=true;
  try{
   const res=await fetch('/api/check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({qid:id,answer:v,hint:!!S.hint[id]})});
   const data=await res.json();
   if(res.ok&&data.ok){S.ok[id]=data.points;save();draw()}
   else{go.disabled=false;m.textContent=data.msg||'Not correct. Re-check the evidence.';m.className='msg bad'}
  }catch(e){go.disabled=false;m.textContent='Backend unreachable. Start Flask server (python app.py).';m.className='msg bad'}
 };
 go.onclick=chk;inp.onkeydown=e=>{if(e.key==='Enter')chk()};
 row.append(inp,go,hb);c.append(row,m,h);return c}

function sqli(){
 const c=el('div','card');let patched=false;
 const u=el('input');u.type='text';u.placeholder='username';u.autocomplete='off';u.maxLength=80;
 const p=el('input');p.type='password';p.placeholder='password';p.autocomplete='off';p.maxLength=80;
 const mode=el('button','g','Mode: Vulnerable'),go=el('button',null,'Login'),out=el('pre');
 mode.onclick=()=>{patched=!patched;mode.textContent='Mode: '+(patched?'Patched (prepared statement)':'Vulnerable')};
 go.onclick=async()=>{
  try{
   const res=await fetch('/api/sqli',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user:u.value,pass:p.value,patched})});
   const data=await res.json();
   out.textContent=data.output||(data.msg||'No response');
  }catch(e){out.textContent='Error contacting /api/sqli'}
 };
 const r1=el('div','row');r1.append(u,p);const r2=el('div','row');r2.append(go,mode);
 c.append(el('div','tag','Backend-verified SQL login lab (/api/sqli)'),r1,r2,out);return c}

function soc(){
 const c=el('div','card'),t=el('div');t.id='term';const inp=el('input');inp.type='text';inp.autocomplete='off';inp.placeholder='type a command, e.g. help or pulse';inp.setAttribute('aria-label','Terminal');
 const w=s=>{t.append(document.createTextNode(s+'\n'));t.scrollTop=t.scrollHeight};
 w('srv1 live-telemetry console ready. Type help.');
 inp.onkeydown=async e=>{
  if(e.key!=='Enter')return;const v=inp.value.trim();inp.value='';if(!v)return;w('$ '+v);
  const [cmd,...a]=v.split(/\s+/),arg=a.join(' ');
  if(cmd==='help'){w('logs | grep <text> | block <ip> | pulse | clear');return}
  if(cmd==='clear'){t.textContent='';return}
  if(['logs','grep','block','pulse'].includes(cmd)){
   try{
    const res=await fetch('/api/soc',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cmd,arg})});
    const data=await res.json();
    if(Array.isArray(data.lines))data.lines.forEach(w);
    else if(data.output)w(data.output);
    else if(data.msg)w(data.msg);
   }catch(err){w('Error contacting /api/soc')}
  }else w('unknown command');
 };
 c.append(t,inp);return c}

function dec(){
 const c=el('div','card'),i=el('input');i.type='text';i.placeholder='paste text here';i.maxLength=200;const o=el('pre'),r=el('div','row');
 const f={Base64:s=>b64(s),Hex:s=>s.replace(/\s/g,'').match(/.{1,2}/g).map(h=>String.fromCharCode(parseInt(h,16))).join(''),ROT13:s=>s.replace(/[a-z]/gi,ch=>{const b=ch<='Z'?65:97;return String.fromCharCode((ch.charCodeAt(0)-b+13)%26+b)})};
 Object.entries(f).forEach(([n,fn])=>{const b=el('button','g','Decode '+n);b.onclick=()=>{try{o.textContent=fn(i.value)}catch(e){o.textContent='Invalid '+n+' input'}};r.append(b)});
 c.append(el('div','tag','Decoder tool'),i,r,o);return c}

function draw(){
 const t=TASKS[cur],v=$('#view');v.textContent='';document.documentElement.style.setProperty('--hot',COL[t.id]);
 v.append(el('h2',null,t.name),el('div','tag','Category: '+t.tag),el('p',null,t.intro));
 (t.ev||[]).forEach(([a,b])=>{const d=el('details'),s=el('summary',null,a);d.open=true;d.append(s,el('pre',null,b));v.append(d)});
 if(t.tool==='sqli')v.append(sqli());if(t.tool==='soc')v.append(soc());if(t.tool==='dec')v.append(dec());
 t.qs.forEach(q=>v.append(question(q)));
 nav();head()}

async function syncProgress(){
 try{
  const res=await fetch('/api/progress');
  if(!res.ok)throw new Error('Progress request failed');
  const data=await res.json();
  if(data&&typeof data.ok==='object'){
   S.ok=data.ok;
   if(typeof data.username==='string')$('#player').value=data.username;
   save();draw();
  }
 }catch(e){$('#score').textContent='Progress sync failed'}
}

async function updateProfile(){
 const player=$('#player');
 player.setCustomValidity('');
 try{
  const res=await fetch('/api/profile',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:getUser()})});
  const data=await res.json();
  if(!res.ok){player.setCustomValidity(data.msg||'Could not update player name.');player.reportValidity();await syncProgress();return}
  player.value=data.username;
 }catch(e){player.setCustomValidity('Could not update player name.');player.reportValidity()}
}

const vault=$('#vault'),snip='USP CYBER LAB — Full-Stack Architecture\nFrontend: HTML5 + CSS3 + IIFE (index.html, style.css, script.js)\nBackend: Flask + SQLite + Gunicorn (app.py)\nSecurity: Session-bound scores, environment-configured lab answers, rate limiting, security headers';
$('#vaultBtn').onclick=()=>{$('#snip').hidden=true;$('#pwMsg').textContent='';vault.showModal()};
$('#pwGo').onclick=()=>{$('#snip').textContent=snip;$('#snip').hidden=false;$('#pwMsg').textContent='Architecture details loaded';$('#pwMsg').className='msg ok'};

const lbModal=$('#lbModal');
$('#lbBtn').onclick=async()=>{
 $('#lbOut').textContent='Loading...';lbModal.showModal();
 try{
  const res=await fetch('/api/leaderboard');
  const rows=await res.json();
  $('#lbOut').textContent=Array.isArray(rows)&&rows.length?rows.map((r,i)=>`${i+1}. ${r.username} — ${r.score} pts`).join('\n'):'No scores saved yet.';
 }catch(e){$('#lbOut').textContent='Could not load leaderboard.'}
};
$('#lbClose').onclick=()=>lbModal.close();

$('#reset').onclick=async()=>{
 if(confirm('Reset all progress?')){
  try{
   const res=await fetch('/api/reset',{method:'POST'});
   if(!res.ok)throw new Error('Reset request failed');
   S={ok:{},hint:{}};save();draw();
  }catch(e){alert('Could not reset progress. Please try again.')}
 }
};

$('#player').onchange=updateProfile;
$('#brand').textContent=CONFIG.brand;
if(CONFIG.logo&&/^[\w.\-\/]+$/.test(CONFIG.logo)){const im=new Image();im.alt='USP Cyber Lab Logo';im.onload=()=>{const l=$('#logo');l.textContent='';l.style.border='0';l.append(im)};im.src=CONFIG.logo}
draw();
syncProgress();
})();
