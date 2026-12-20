import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Activity, ArrowLeft, Bell, ChartNoAxesCombined, Check, ChevronDown, CircleHelp, FileVideo, Fish, HardDrive, LayoutDashboard, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Plus, ShieldCheck, UploadCloud, X, RefreshCw, Trash2, RotateCcw, Play, CheckCircle2, LoaderCircle } from 'lucide-react';
import Brand from '../components/Brand';
import { api, ApiError } from '../lib/api';
import type { User, Tank, Analysis, AnalysisStatus, AnalysisResult, AnalysisDetectionFrame, EventRecord, NotificationRecord, StorageOverview } from '../lib/api';

const Folder = lazy(() => import('../components/reactbits/Folder'));
const nav = [
  { label: 'Overview', path: '/app/overview', icon: LayoutDashboard },
  { label: 'Create tank', path: '/app/tanks', icon: Plus },
  { label: 'Upload', path: '/app/upload', icon: UploadCloud },
  { label: 'Analysis', path: '/app/analysis', icon: Activity },
  { label: 'Detection', path: '/app/detection', icon: ChartNoAxesCombined },
  { label: 'Notifications', path: '/app/notifications', icon: Bell },
  { label: 'Storage', path: '/app/storage', icon: HardDrive },
];

function errorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Your session has expired. Please sign in again.';
    return error.message;
  }
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}
function saveDisplayUser(user: User) {
  sessionStorage.setItem('sundu-preview-user', JSON.stringify(user));
}

export function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const navigate = useNavigate();
  const [name,setName]=useState(''); const [email,setEmail]=useState(''); const [password,setPassword]=useState('');
  const [busy,setBusy]=useState(false); const [error,setError]=useState('');
  const [apiWarmed,setApiWarmed]=useState(false);
  const signup=mode==='signup';
  useEffect(()=>{
    let active=true;
    void api.warm().then(()=>{if(active)setApiWarmed(true);}).catch(()=>{if(active)setApiWarmed(false);});
    return ()=>{active=false;};
  },[]);
  async function submit(e:FormEvent) {
    e.preventDefault(); setError('');
    if (!email.includes('@') || password.length<8 || (signup && !name.trim())) {
      setError('Enter a valid email, a password with at least 8 characters, and your name when signing up.'); return;
    }
    setBusy(true);
    try {
      const user=signup ? await api.register(name.trim(),email.trim(),password) : await api.login(email.trim(),password);
      saveDisplayUser(user);
      navigate('/app/overview',{replace:true});
    } catch(cause) {
      if (!signup && cause instanceof ApiError && cause.status === 401) {
        setError('Email or password is incorrect. Check your details and try again.');
      } else {
        setError(errorMessage(cause));
      }
    } finally { setBusy(false); }
  }
  return <main className="auth-page"><div className="auth-top"><Brand/><Link to="/" className="back-home"><ArrowLeft size={15}/> Back to Sundu</Link></div>
    <div className="auth-layout"><div className="auth-story"><span className="eyebrow">A calmer way to keep watch</span><h1>Care starts<br/>with <em>noticing.</em></h1><p>Bring your fish videos, observations and care history together in one place.</p><div className="auth-fish"><Fish size={110} strokeWidth={.8}/><span className="auth-bubble bubble-a"/><span className="auth-bubble bubble-b"/></div></div>
      <div className="auth-panel"><form className="auth-card" onSubmit={submit}><span className="eyebrow">SUNDU / YOUR SPACE</span><h2>{signup?'Create your account':'Welcome back'}</h2><p>{signup?'Start keeping a clearer record of your fish.':'Sign in to continue to your fish-care space.'}</p>
        {signup&&<label>Your name<input value={name} onChange={e=>setName(e.target.value)} placeholder="How should we call you?" autoComplete="name" required maxLength={80}/></label>}
        <label>Email address<input type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" required/></label>
        <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="At least 8 characters" autoComplete={signup?'new-password':'current-password'} required minLength={8}/></label>
        {!apiWarmed&&!error&&<p className="form-note" role="status">Connecting to secure sign-in…</p>}
        {error&&<p className="form-error" role="alert">{error}</p>}
        <button className="button button-primary auth-submit" disabled={busy}>{busy?(apiWarmed?'Signing in…':'Waking secure sign-in…'):signup?'Create account':'Sign in'} <span>→</span></button>
        <div className="auth-switch">{signup?'Already have an account?':'New to Sundu?'} <Link to={signup?'/app/login':'/app/signup'}>{signup?'Sign in':'Create an account'}</Link></div>
        <div className="preview-disclaimer"><ShieldCheck size={14}/> Your password is sent securely and stored as a one-way hash.</div>
      </form></div>
    </div>
  </main>;
}

function SideNav({active,user,onClose,onCollapse,onSignOut}:{active:string;user:User;onClose:()=>void;onCollapse:()=>void;onSignOut:()=>void}) {
  return <><div className="app-sidebar-head"><Brand/><div className="sidebar-head-actions"><button className="sidebar-collapse" onClick={onCollapse} aria-label="Tuck sidebar away"><PanelLeftClose size={18}/></button><button className="sidebar-close" onClick={onClose} aria-label="Close menu"><X/></button></div></div>
    <div className="sidebar-user"><div className="avatar">{user.name.slice(0,1).toUpperCase()}</div><div><strong>{user.name}</strong><small>My fish-care space</small></div><ChevronDown size={15}/></div>
    <div className="sidebar-label">WORKSPACE</div><nav className="app-nav">{nav.map(item=>{const Icon=item.icon;return <Link key={item.path} to={item.path} onClick={onClose} className={active===item.path?'active':''}><Icon size={18}/><span>{item.label}</span></Link>;})}</nav>
    <div className="sidebar-help"><div className="help-icon"><CircleHelp size={18}/></div><strong>Need a hand?</strong><p>Your video should show the fish clearly for a useful observation.</p><a href="/#solution">How Sundu works ↗</a></div>
    <button className="sidebar-logout" onClick={onSignOut}><LogOut size={17}/> Sign out</button>
  </>;
}

function PageHeader({eyebrow,title,description,action}:{eyebrow:string;title:string;description:string;action?:ReactNode}) {
  return <div className="portal-section-title"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>{action}</div>;
}
function StatusChip({status}:{status:string}) {
  const s=status.toUpperCase();
  const label=s==='DONE'?'Ready':s==='QUEUED'?'Queued':s==='RUNNING'?'Processing':s==='FAILED'?'Failed':s;
  return <span className={'status-chip status-'+s.toLowerCase()}>{label}</span>;
}
function TankFishPanel({tank}:{tank:Tank}) {
  const [expanded,setExpanded]=useState(false);
  const [fish,setFish]=useState<Awaited<ReturnType<typeof api.fish.list>>>([]);
  const [events,setEvents]=useState<EventRecord[]>([]);
  const [name,setName]=useState('');
  const [newNotes,setNewNotes]=useState('');
  const [editing,setEditing]=useState<string|null>(null);
  const [editName,setEditName]=useState('');
  const [editNotes,setEditNotes]=useState('');
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  async function load(){try{const values=await Promise.all([api.fish.list(tank.id),api.events.list(undefined,tank.id)]);setFish(values[0]);setEvents(values[1]);setError('');}catch(cause){setError(errorMessage(cause));}}
  useEffect(()=>{if(expanded)void load();},[expanded,tank.id]);
  async function add(e:FormEvent){e.preventDefault();if(!name.trim())return;setBusy(true);setError('');try{await api.fish.create(tank.id,name.trim(),newNotes.trim()||undefined);setName('');setNewNotes('');await load();}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  async function rename(id:string){if(!editName.trim())return;setBusy(true);setError('');try{await api.fish.rename(id,editName.trim(),editNotes.trim()||undefined);setEditing(null);setEditName('');setEditNotes('');await load();}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  async function archive(id:string){setBusy(true);setError('');try{await api.fish.archive(id);await load();}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  return <div className="tank-fish-panel">
    <button type="button" className="text-link" aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)}><Fish size={15}/>{expanded?'Hide fish records':'Manage fish'}</button>
    {expanded&&<div className="tank-fish-content">
      {fish.length===0?<small>No individual fish records yet.</small>:<div className="fish-overview-grid">{fish.map(item=>{const related=events.filter(event=>event.trackLabel===item.name);return <article className="fish-overview-card" key={item.id}>
        <div className="fish-overview-icon"><Fish size={20}/></div>
        {editing===item.id?<form className="fish-edit-form" onSubmit={e=>{e.preventDefault();void rename(item.id);}}><input value={editName} onChange={e=>setEditName(e.target.value)} maxLength={80} aria-label="Rename fish"/><textarea value={editNotes} onChange={e=>setEditNotes(e.target.value)} maxLength={2000} rows={2} placeholder="Care notes (optional)" aria-label="Care notes"/><button className="button button-quiet button-small" disabled={busy}>Save</button></form>:<><strong>{item.name}</strong>{item.notes&&<small className="fish-care-note">{item.notes}</small>}</>}
        <small>{related.length} linked behaviour {related.length===1?'event':'events'}</small>
        {related.length>0&&<small>{related.filter(event=>event.resolved).length} reviewed · {related.filter(event=>!event.resolved).length} open</small>}
        <div className="fish-overview-actions">{editing!==item.id&&<button type="button" className="text-link" onClick={()=>{setEditing(item.id);setEditName(item.name);setEditNotes(item.notes||'');}}>Rename</button>}<button type="button" className="text-link" onClick={()=>void archive(item.id)} disabled={busy}>Archive</button></div>
      </article>;})}</div>}
      {events.some(event=>!fish.some(item=>item.name===event.trackLabel))&&<small className="form-note">Some model tracks are not linked to a named fish record yet.</small>}
      {fish.length<tank.fishCount&&<form className="tank-fish-add" onSubmit={add}><input value={name} onChange={e=>setName(e.target.value)} placeholder="Fish name" maxLength={80} aria-label="Fish name"/><textarea value={newNotes} onChange={e=>setNewNotes(e.target.value)} placeholder="Care note (optional)" maxLength={2000} rows={1} aria-label="Care note"/><button className="button button-quiet button-small" disabled={busy||!name.trim()}><Plus size={14}/> Add</button></form>}
      {error&&<small className="form-error">{error}</small>}
    </div>}
  </div>;
}

function TankCard({tank,onUpdated,onDeleted}:{tank:Tank;onUpdated:(tank:Tank)=>void;onDeleted:(id:string)=>void}) {
  const [editing,setEditing]=useState(false);
  const [name,setName]=useState(tank.name);
  const [fishCount,setFishCount]=useState(String(tank.fishCount));
  const [volume,setVolume]=useState(tank.volume===null?'':String(tank.volume));
  const [temperature,setTemperature]=useState(tank.temperature===null?'':String(tank.temperature));
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  async function save(e:FormEvent){e.preventDefault();setError('');setBusy(true);try{const updated=await api.tanks.update(tank.id,{name:name.trim(),fishCount:Number(fishCount),volume:volume?Number(volume):undefined,temperature:temperature?Number(temperature):undefined});onUpdated(updated);setEditing(false);}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  async function remove(){if(!window.confirm('Delete this tank? Tanks with video records cannot be deleted.'))return;setError('');setBusy(true);try{await api.tanks.delete(tank.id);onDeleted(tank.id);}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  return <article className="tank-card">
    <div className="tank-card-icon"><Fish size={24}/></div><span className="tank-status">YOUR TANK</span>
    {editing?<form className="tank-edit-form" onSubmit={save}><label>Tank name<input value={name} onChange={e=>setName(e.target.value)} maxLength={100} required/></label><label>Fish capacity<input type="number" min="1" max="100" value={fishCount} onChange={e=>setFishCount(e.target.value)} required/></label><label>Volume (litres)<input type="number" min="1" value={volume} onChange={e=>setVolume(e.target.value)}/></label><label>Temperature (°C)<input type="number" min="0" max="40" step="0.1" value={temperature} onChange={e=>setTemperature(e.target.value)}/></label><div className="fish-overview-actions"><button className="button button-primary button-small" disabled={busy}>Save changes</button><button type="button" className="button button-quiet button-small" onClick={()=>setEditing(false)}>Cancel</button></div></form>:<><h3>{tank.name}</h3><p>{tank.fishCount} fish{tank.volume?' · '+tank.volume+' L':''}</p><div className="tank-meta">{tank.temperature!==null?'Water temperature '+tank.temperature+'°C':'Temperature not added'}</div><div className="tank-card-actions"><button className="text-link" onClick={()=>setEditing(true)}>Edit tank</button><button className="text-link" onClick={()=>void remove()} disabled={busy}>Delete</button></div><Link to="/app/upload">Upload a video <span>→</span></Link><TankFishPanel tank={tank}/></>}
    {error&&<p className="form-error">{error}</p>}
  </article>;
}

function Overview({user,tanks,analyses,onCreate,onRefresh,onTankUpdated,onTankDeleted}:{user:User;tanks:Tank[];analyses:Analysis[];onCreate:()=>void;onRefresh:()=>void;onTankUpdated:(tank:Tank)=>void;onTankDeleted:(id:string)=>void}) {
  return <div className="portal-content"><div className="portal-welcome-panel"><div className="portal-welcome"><div><span className="eyebrow">YOUR AQUARIUM SPACE</span><h1>A little more <em>understanding.</em></h1><p>Welcome back, {user.name}. Keep your tanks, video observations and care notes together.</p></div></div></div>
    <div className="portal-section-title"><div><span className="eyebrow">OVERVIEW</span><h2>Your tanks</h2></div><button className="button button-primary button-small" onClick={onCreate}><Plus size={16}/> Create tank</button></div>
    {tanks.length===0?<div className="empty-state"><div className="empty-art"><Fish size={48}/></div><h3>Your first tank starts here.</h3><p>Create a tank to organise your fish and link future video uploads to it.</p><button className="button button-primary" onClick={onCreate}>Create your first tank <ArrowLeft className="rotate-180" size={16}/></button></div>:
      <div className="tank-grid">{tanks.map(t=><TankCard key={t.id} tank={t} onUpdated={onTankUpdated} onDeleted={onTankDeleted}/>)}</div>}
    <div className="portal-section-title section-title-spaced"><div><span className="eyebrow">RECENT ACTIVITY</span><h2>Recent analyses</h2></div><button className="text-link" onClick={onRefresh}><RefreshCw size={15}/> Refresh</button></div>
    {analyses.length===0?<div className="list-empty"><FileVideo size={20}/><span>No videos uploaded yet.</span><Link to="/app/upload">Upload your first clip</Link></div>:<div className="recent-list">{analyses.slice(0,4).map(a=><div className="recent-row" key={a.id}><FileVideo/><div><strong>{a.filename}</strong><small>{new Date(a.createdAt).toLocaleString()}</small></div><StatusChip status={a.status}/></div>)}</div>}
  </div>;
}

function CreateTank({onSaved}:{onSaved:(tank:Tank)=>void}) {
  const [name,setName]=useState('');const [fishCount,setFishCount]=useState('1');const [volume,setVolume]=useState('');const [temperature,setTemperature]=useState('');const [error,setError]=useState('');const [busy,setBusy]=useState(false);
  async function submit(e:FormEvent){e.preventDefault();setError('');const count=Number(fishCount);if(!name.trim()||!Number.isInteger(count)||count<1||count>100){setError('Enter a tank name and a fish count between 1 and 100.');return;}setBusy(true);try{onSaved(await api.tanks.create({name:name.trim(),fishCount:count,volume:volume?Number(volume):undefined,temperature:temperature?Number(temperature):undefined}));}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  return <div className="portal-content"><PageHeader eyebrow="TANK DETAILS" title="Create a tank" description="Give your aquarium a name and add the details you know."/><form className="portal-form" onSubmit={submit}>
    <label>Tank name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Living room aquarium" required maxLength={100}/></label>
    <div className="form-two"><label>Number of fish<input type="number" min="1" max="100" value={fishCount} onChange={e=>setFishCount(e.target.value)} required/></label><label>Water volume (litres)<input type="number" min="1" value={volume} onChange={e=>setVolume(e.target.value)} placeholder="Optional"/></label></div>
    <label>Water temperature (°C)<input type="number" min="0" max="40" step="0.1" value={temperature} onChange={e=>setTemperature(e.target.value)} placeholder="Optional"/></label>
    {error&&<p className="form-error" role="alert">{error}</p>}<div className="form-actions"><Link to="/app/overview" className="button button-quiet">Cancel</Link><button className="button button-primary" disabled={busy}>{busy?'Saving…':'Save tank'} <Check size={16}/></button></div>
  </form></div>;
}

function Upload({tanks,onSaved}:{tanks:Tank[];onSaved:()=>void}) {
  const inputRef=useRef<HTMLInputElement>(null);const [file,setFile]=useState<File|null>(null);const [view,setView]=useState<'side'|'top'>('side');const [tankId,setTankId]=useState(tanks[0]?.id||'');const [error,setError]=useState('');const [seenBefore,setSeenBefore]=useState(false);const [fishName,setFishName]=useState('');const [busy,setBusy]=useState(false);const [uploadProgress,setUploadProgress]=useState(0);
  function select(f:File|undefined){setError('');if(!f)return;const ext=f.name.toLowerCase().split('.').pop();const valid=['video/mp4','video/quicktime','video/webm'].includes(f.type)||['mp4','mov','webm'].includes(ext||'');if(!valid){setError('Choose an MP4, MOV or WebM video.');return;}if(f.size>50*1024*1024){setError('The file must be 50 MB or smaller.');return;}const probe=document.createElement('video');const url=URL.createObjectURL(f);probe.preload='metadata';probe.onloadedmetadata=()=>{const d=probe.duration;URL.revokeObjectURL(url);if(!Number.isFinite(d)||d<=0){setFile(null);setError('The selected video has invalid duration.');}else if(d>60){setFile(null);setError('The video must be 60 seconds or shorter.');}else setFile(f);};probe.onerror=()=>{URL.revokeObjectURL(url);setFile(null);setError('This video could not be read. Try another MP4, MOV or WebM clip.');};probe.src=url;}
  async function submit(e:FormEvent){e.preventDefault();setError('');if(!file){setError('Choose a valid video first.');return;}if(!tankId){setError('Create or choose a tank before uploading.');return;}setBusy(true);setUploadProgress(0);try{await api.analyses.upload(file,{tankId,viewType:view,fishName:fishName.trim()||undefined,seenBefore},setUploadProgress);onSaved();}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  return <div className="portal-content"><PageHeader eyebrow="VIDEO OBSERVATION" title="Upload a video" description="Choose a clear clip of your fish. Sundu works with uploaded footage, not a live camera."/>
    {tanks.length===0&&<div className="upload-tank-notice"><div className="upload-tank-notice-icon"><Fish size={25}/></div><div className="upload-tank-notice-copy"><span className="eyebrow">ONE QUICK SETUP</span><strong>Create a tank first</strong><p>Your upload needs to be linked to an aquarium. Set up your tank before adding a video.</p><Link to="/app/tanks">Create tank <ArrowLeft className="rotate-180" size={16}/></Link></div></div>}
    <form className="upload-layout" onSubmit={submit}><div><button type="button" className={'dropzone '+(file?'has-file':'')} onClick={()=>inputRef.current?.click()} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();select(e.dataTransfer.files[0]);}}>
      <input ref={inputRef} type="file" accept="video/mp4,video/quicktime,video/webm" hidden onChange={e=>select(e.target.files?.[0])}/>
      {file?<><div className="drop-icon"><Check size={25}/></div><strong>{file.name}</strong><span>{(file.size/1024/1024).toFixed(1)} MB · Ready to upload</span><small>Click to choose a different video</small></>:<><div className="drop-icon"><UploadCloud size={28}/></div><strong>Drop your video here</strong><span>or browse files from your device</span><small>MP4, MOV or WebM · Up to 50 MB · Up to 60 seconds</small></>}
    </button><label className="toggle-row"><span><strong>Have you analysed this fish before?</strong><small>Helps organise repeat observations in your history.</small></span><input type="checkbox" checked={seenBefore} onChange={e=>setSeenBefore(e.target.checked)}/></label></div>
    <div className="upload-details"><label>Fish name (optional)<input value={fishName} onChange={e=>setFishName(e.target.value)} placeholder="e.g. Sundu" maxLength={80}/></label>
      <label>Choose a tank<select value={tankId} onChange={e=>setTankId(e.target.value)}><option value="">Select a tank</option>{tanks.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
      <fieldset><legend>Camera view</legend><div className="view-choice"><button type="button" className={view==='side'?'selected':''} onClick={()=>setView('side')}><span className="view-diagram side-view"/>Side view</button><button type="button" className={view==='top'?'selected':''} onClick={()=>setView('top')}><span className="view-diagram top-view"/>Top view</button></div><small>Vertical position indicators are available for side-view footage only.</small></fieldset>
      <div className="upload-disclaimer"><ShieldCheck size={16}/> Clips are checked for format, size and readability before analysis.</div>
      {error&&<p className="form-error" role="alert">{error}</p>}{busy&&<div className="upload-progress" role="status"><div><span>Uploading video</span><strong>{uploadProgress}%</strong></div><div className="progress-track"><span style={{width:uploadProgress+'%'}}/></div></div>}<button className="button button-primary upload-submit" disabled={!file||!tanks.length||busy}>{busy?'Uploading securely…':'Upload and analyse'} <ArrowLeft className="rotate-180" size={16}/></button>
      <p className="form-note">The video uploads directly to private storage. Sundu samples the video and runs its fish detector. Bounding boxes are shown on sampled frames; tracking and behaviour analysis are not enabled yet.</p>
    </div></form>
  </div>;
}

function AnalysisPage({analyses,onRefresh}:{analyses:Analysis[];onRefresh:()=>void}) {
  const [statuses,setStatuses]=useState<Record<string,AnalysisStatus>>({});
  const [results,setResults]=useState<Record<string,AnalysisResult>>({});
  const [videos,setVideos]=useState<Record<string,string>>({});
  const [annotated,setAnnotated]=useState<Record<string,string>>({});
  const [crops,setCrops]=useState<Record<string,string>>({});
  const [events,setEvents]=useState<Record<string,EventRecord[]>>({});
  const [tipIndex,setTipIndex]=useState(0);
  const [error,setError]=useState('');
  const tips=['Keep water quality stable and check it regularly.','Avoid sudden changes to tank temperature.','Provide enough space and hiding places for fish.','Observe feeding patterns and note unusual changes.'];
  async function refresh(){
    setError('');
    try {
      const pairs=await Promise.all(analyses.map(async a=>[a.id,await api.analyses.status(a.id)] as const));
      setStatuses(old=>({...old,...Object.fromEntries(pairs)}));
      const done=pairs.filter(p=>p[1].resultAvailable);
      const resultPairs=await Promise.all(done.map(async p=>[p[0],await api.analyses.result(p[0])] as const));
      setResults(old=>({...old,...Object.fromEntries(resultPairs)}));
      const eventPairs=await Promise.all(done.map(async p=>[p[0],await api.events.list(p[0])] as const));
      setEvents(old=>({...old,...Object.fromEntries(eventPairs)}));
    } catch(cause){setError(errorMessage(cause));}
  }
  useEffect(()=>{void refresh();},[analyses.map(a=>a.id+':'+a.status).join('|')]);
  useEffect(()=>{const timer=window.setInterval(()=>{if(analyses.some(a=>['QUEUED','RUNNING'].includes(statuses[a.id]?.status||a.status)))void refresh();},3000);return()=>window.clearInterval(timer);},[analyses,statuses]);
  useEffect(()=>{const timer=window.setInterval(()=>{if(analyses.some(a=>['QUEUED','RUNNING'].includes(statuses[a.id]?.status||a.status)))setTipIndex(v=>(v+1)%tips.length);},7000);return()=>window.clearInterval(timer);},[analyses,statuses]);
  async function showVideo(id:string){try{const url=await api.analyses.videoUrl(id);setVideos(old=>({...old,[id]:url}));}catch(cause){setError(errorMessage(cause));}}
  async function showAnnotated(id:string){try{const url=await api.analyses.annotatedVideoUrl(id);setAnnotated(old=>({...old,[id]:url}));}catch(cause){setError(errorMessage(cause));}}
  async function showCrop(id:string,faceCrop:string){try{const filename=faceCrop.split('/').pop()||'';const url=await api.analyses.cropUrl(id,filename);setCrops(old=>({...old,[id+':'+filename]:url}));}catch(cause){setError(errorMessage(cause));}}
  return <div className="portal-content"><PageHeader eyebrow="VIDEO RESULTS" title="Analysis" description="Track processing and review the available results." action={<button className="button button-quiet button-small" onClick={()=>{onRefresh();void refresh();}}><RefreshCw size={15}/> Refresh</button>}/>
    {error&&<p className="form-error" role="alert">{error}</p>}
    {analyses.length===0?<div className="empty-state compact-empty"><div className="empty-art"><Activity size={42}/></div><h3>No analysis sessions yet.</h3><p>Upload a video linked to one of your tanks to create an analysis session.</p><Link className="button button-primary" to="/app/upload">Upload a video <ArrowLeft className="rotate-180" size={16}/></Link></div>:
      <div className="analysis-list">{analyses.map(a=>{
        const s=statuses[a.id];const status=s?.status||a.status;const result=results[a.id];const analysisEvents=events[a.id]||[];
        const high=analysisEvents.filter(event=>event.severity==='HIGH'&&!event.resolved);
        const coverage = result?.detectionSummary && result.detectionSummary.sampledFrames > 0
          ? (result.detectionSummary.framesWithDetections / result.detectionSummary.sampledFrames) * 100
          : null;
        return <article className="analysis-card" key={a.id}>
          <div className="analysis-card-head"><div className="analysis-file-icon"><FileVideo size={21}/></div><div className="analysis-file-copy"><strong>{a.filename}</strong><small>{a.viewType} view · {new Date(a.createdAt).toLocaleString()}</small></div><StatusChip status={status}/></div>
          {['QUEUED','RUNNING'].includes(status)&&<><div className="analysis-progress"><div><span>{status==='QUEUED'?'Waiting for worker':'Processing video'}</span><strong>{s?.progress??a.progress}%</strong></div><div className="progress-track"><span style={{width:(s?.progress??a.progress)+'%'}}/></div></div><p className="analysis-tip">{tips[tipIndex]}</p></>}
          {status==='FAILED'&&<p className="form-error">{s?.error||'This video could not be processed. Please try again.'}</p>}
          {high.length>0&&<div className="analysis-alert" role="alert"><strong>Possible stress signs recorded</strong><p>{high.map(e=>e.behaviour).join(' · ')}</p><small>These are behavioural observations, not a veterinary diagnosis.</small></div>}
          {result&&<div className="analysis-result-note"><strong>{result.mode==='MOCK_NO_MODEL'?'Model integration pending':result.mode==='DETECTOR_ONLY'?'Fish detection complete':'Analysis result'}</strong><p>{(result.warnings||[]).join(' ')||'Results are ready.'}</p></div>}
          {result?.detectionSummary&&<div className="analysis-detection-summary"><h3>Object detection summary</h3><div className="analysis-detection-grid"><div><span>Frames sampled</span><strong>{result.detectionSummary.sampledFrames}</strong></div><div><span>Frames with detections</span><strong>{result.detectionSummary.framesWithDetections}</strong></div><div><span>Fish boxes</span><strong>{result.detectionSummary.totalBoxes}</strong></div><div><span>Peak boxes per frame</span><strong>{result.detectionSummary.peakBoxesPerFrame}</strong></div></div><p>Confidence threshold: {(result.detectionSummary.confidenceThreshold*100).toFixed(0)}% · Mean detection confidence: {typeof result.detectionSummary.meanDetectionConfidence==='number'?(result.detectionSummary.meanDetectionConfidence*100).toFixed(1)+'%':'—'} · Detection coverage: {coverage===null?'—':coverage.toFixed(1)+'%'} of sampled frames. Detections are per-frame only; stable fish identities and behaviour metrics are not enabled yet.</p>{coverage!==null&&coverage<50&&<p className="analysis-low-coverage" role="status">Low detection coverage: fish were detected in fewer than half of the sampled frames. This result may miss visible fish; do not treat the displayed boxes as a complete count.</p>}{(result.detectionFrames?.length||0)>0&&<div className="analysis-detection-frames"><strong>Sampled frames with detections</strong>{result.detectionFrames?.slice(0,6).map(frame=><span key={frame.frameIndex}>Frame {frame.frameIndex} · {frame.timeSec===null?'time unavailable':frame.timeSec.toFixed(2)+'s'} · {frame.detectionCount} fish boxes · top confidence {(Math.max(...frame.boxes.map(box=>box.confidence))*100).toFixed(1)}%</span>)}</div>}</div>}
          {result?.fish?.length>0&&<div className="analysis-fish-grid">{result.fish.map(fish=><div className="analysis-fish-card" key={fish.id}><strong>{fish.id}</strong>{fish.verdict&&<StatusChip status={fish.verdict}/ >}{typeof fish.stressScore==='number'&&<span>Behaviour score: {fish.stressScore}</span>}{fish.faceCrop&&<button className="text-link" onClick={()=>void showCrop(a.id,fish.faceCrop||'')}>View fish crop</button>}{crops[a.id+':'+(fish.faceCrop?.split('/').pop()||'')]&&<img src={crops[a.id+':'+(fish.faceCrop?.split('/').pop()||'')]} alt={fish.id+' crop'}/>}</div>)}</div>}
          {analysisEvents.length>0&&<div className="analysis-events"><h3>Detected behaviour</h3><div className="analysis-table-wrap"><table className="analysis-table"><thead><tr><th>Detected behaviour</th><th>Possible cause</th><th>Suggestion</th></tr></thead><tbody>{analysisEvents.map(event=><tr key={event.id}><td>{event.behaviour}</td><td>{event.possibleCause||'Not specified'}</td><td>{event.suggestion||'No suggestion recorded'}</td></tr>)}</tbody></table></div></div>}
          <div className="analysis-actions"><button className="button button-quiet button-small" onClick={()=>void showVideo(a.id)}><Play size={15}/> View original video</button>{result?.annotatedVideoKey&&<button className="button button-quiet button-small" onClick={()=>void showAnnotated(a.id)}><Play size={15}/> View annotated video</button>}</div>
          {videos[a.id]&&<DetectionVideo src={videos[a.id]} frames={result?.detectionFrames||[]}/>}
          {annotated[a.id]&&<video className="analysis-video" controls preload="metadata" src={annotated[a.id]}/>}
        </article>;
      })}</div>}
  </div>;
}


function DetectionVideo({src,frames}:{src:string;frames:AnalysisDetectionFrame[]}) {
  const [time,setTime]=useState(0);
  const [dimensions,setDimensions]=useState({width:0,height:0});
  const active=frames.reduce<AnalysisDetectionFrame|null>((best,frame)=>{
    const frameTime=frame.timeSec??0;
    if(!best)return frame;
    return Math.abs(frameTime-time)<Math.abs((best.timeSec??0)-time)?frame:best;
  },null);
  const sampleWindow=1/Math.max(1,frames.length>1?1/Math.max(0.05,(frames[1].timeSec??0.125)-(frames[0].timeSec??0)):8);
  const showBoxes=!!active&&active.boxes.length>0&&Math.abs((active.timeSec??0)-time)<=Math.max(0.22,sampleWindow*0.65);
  return <div className="analysis-video-stage">
    <video className="analysis-video" controls preload="metadata" src={src}
      onTimeUpdate={event=>setTime(event.currentTarget.currentTime)}
      onLoadedMetadata={event=>setDimensions({width:event.currentTarget.videoWidth,height:event.currentTarget.videoHeight})}/>
    {showBoxes&&dimensions.width>0&&dimensions.height>0&&<svg className="analysis-box-overlay" viewBox={`0 0 ${dimensions.width} ${dimensions.height}`} preserveAspectRatio="xMidYMid meet" aria-label="Fish detection bounding boxes">
      {active!.boxes.map((box,index)=><g key={index}>
        <rect x={box.x1} y={box.y1} width={Math.max(0,box.x2-box.x1)} height={Math.max(0,box.y2-box.y1)} fill="none" stroke="#38e7a4" strokeWidth={Math.max(2,dimensions.width/360)} vectorEffect="non-scaling-stroke"/>
        <text x={box.x1+4} y={Math.max(16,box.y1-5)} fill="#071d37" stroke="#38e7a4" strokeWidth="0.7" paintOrder="stroke" fontSize={Math.max(13,dimensions.width/65)} fontWeight="700">{`FISH ${(box.confidence*100).toFixed(0)}%`}</text>
      </g>)}
    </svg>}
    {frames.length>0&&<p className="analysis-video-hint">Green boxes appear when playback reaches a sampled frame with a fish detection. Frame-level detections only; tracking is not enabled yet.</p>}
  </div>;
}

function DetectionPage() {
  const [events,setEvents]=useState<EventRecord[]>([]);const [error,setError]=useState('');const [busy,setBusy]=useState(true);const [severity,setSeverity]=useState('ALL');const [resolved,setResolved]=useState('ALL');
  async function load(){setBusy(true);setError('');try{setEvents(await api.events.list());}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  useEffect(()=>{void load();},[]);
  async function resolve(id:string){try{await api.events.resolve(id);await load();}catch(cause){setError(errorMessage(cause));}}
  const filtered=events.filter(event=>(severity==='ALL'||event.severity===severity)&&(resolved==='ALL'||(resolved==='OPEN'?!event.resolved:event.resolved)));
  return <div className="portal-content"><PageHeader eyebrow="OBSERVED EVENTS" title="Detection" description="Review possible behaviour indicators recorded from uploaded videos." action={<button className="button button-quiet button-small" onClick={()=>void load()}><RefreshCw size={15}/> Refresh</button>}/>
    {error&&<p className="form-error">{error}</p>}<div className="event-filters"><label>Severity<select value={severity} onChange={e=>setSeverity(e.target.value)}><option value="ALL">All severities</option><option value="HIGH">High</option><option value="MEDIUM">Medium</option><option value="LOW">Low</option></select></label><label>Status<select value={resolved} onChange={e=>setResolved(e.target.value)}><option value="ALL">All events</option><option value="OPEN">Needs review</option><option value="RESOLVED">Reviewed</option></select></label></div>{busy?<p className="form-note">Loading events…</p>:events.length===0?<div className="empty-state compact-empty"><div className="empty-art"><ChartNoAxesCombined size={42}/></div><h3>No behaviour events yet.</h3><p>Events will appear when a validated behaviour pipeline is connected. No detections are being fabricated.</p><Link className="button button-primary" to="/app/upload">Upload a video <ArrowLeft className="rotate-180" size={16}/></Link></div>:filtered.length===0?<div className="list-empty">No events match these filters.</div>:<div className="recent-list">{filtered.map(event=><article className="event-row" key={event.id}><div><StatusChip status={event.severity}/><strong>{event.behaviour}</strong><p>{event.possibleCause||'No possible cause recorded.'}</p><small>{event.suggestion||'No suggestion recorded.'} · {event.startSeconds}s–{event.endSeconds}s</small></div>{!event.resolved&&<button className="button button-quiet button-small" onClick={()=>void resolve(event.id)}>Mark reviewed <Check size={14}/></button>}</article>)}</div>}
  </div>;
}

function NotificationsPage() {
  const [items,setItems]=useState<NotificationRecord[]>([]);const [unread,setUnread]=useState(0);const [error,setError]=useState('');const [busy,setBusy]=useState(true);
  async function load(){setBusy(true);setError('');try{const data=await api.notifications.list();setItems(data.items);setUnread(data.unreadCount);}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  useEffect(()=>{void load();},[]);
  async function read(id:string){try{await api.notifications.read(id);await load();}catch(cause){setError(errorMessage(cause));}}
  async function readAll(){try{await api.notifications.readAll();await load();}catch(cause){setError(errorMessage(cause));}}
  return <div className="portal-content"><PageHeader eyebrow="UPDATES & ALERTS" title="Notifications" description="Important observations and application updates in one place." action={unread>0?<button className="button button-quiet button-small" onClick={()=>void readAll()}>Mark all read</button>:undefined}/>
    {error&&<p className="form-error">{error}</p>}{busy?<p className="form-note">Loading notifications…</p>:items.length===0?<div className="empty-state compact-empty"><div className="empty-art"><Bell size={42}/></div><h3>You are all caught up.</h3><p>Notifications will appear when the analysis system records an update.</p></div>:<div className="recent-list">{items.map(item=><article className={'notification-row '+(item.readAt?'is-read':'')} key={item.id}><div><strong>{item.title}</strong><p>{item.message}</p><small>{new Date(item.createdAt).toLocaleString()}</small></div>{!item.readAt&&<button className="button button-quiet button-small" onClick={()=>void read(item.id)}>Mark read</button>}</article>)}</div>}
  </div>;
}

function formatBytes(bytes:number){if(bytes<1024*1024)return (bytes/1024).toFixed(0)+' KB';return (bytes/1024/1024).toFixed(1)+' MB';}
function StoragePage() {
  const [data,setData]=useState<StorageOverview|null>(null);const [error,setError]=useState('');const [busy,setBusy]=useState(true);
  async function load(){setBusy(true);setError('');try{setData(await api.storage.overview());}catch(cause){setError(errorMessage(cause));}finally{setBusy(false);}}
  useEffect(()=>{void load();},[]);
  async function remove(id:string){try{await api.storage.remove(id);await load();}catch(cause){setError(errorMessage(cause));}}
  async function restore(id:string){try{await api.storage.restore(id);await load();}catch(cause){setError(errorMessage(cause));}}
  const used=data?Math.min(100,Math.round(data.usedBytes/data.quotaBytes*100)):0;
  return <div className="portal-content"><PageHeader eyebrow="YOUR VIDEO LIBRARY" title="Storage" description="Manage uploaded clips, available space and recently deleted videos." action={<button className="button button-quiet button-small" onClick={()=>void load()}><RefreshCw size={15}/> Refresh</button>}/>
    <section className="storage-folder-card"><div className="storage-folder-copy"><span className="eyebrow">SUNDU LIBRARY</span><h2>Your videos,<br/><em>neatly kept.</em></h2><p>Original clips and analysis records stay organised in your private library.</p>
      {data&&<><div className="storage-meter"><div><strong>{formatBytes(data.usedBytes)} used</strong><span>{formatBytes(data.availableBytes)} available</span></div><div className="progress-track"><span style={{width:used+'%'}}/></div><small>{formatBytes(data.quotaBytes)} total quota · {used}% used</small></div></>}
    </div><div className="storage-folder-stage"><Suspense fallback={<div className="storage-folder-placeholder" aria-hidden="true"/>}><Folder label="My storage" items={[{title:'Original clips',description:'Uploaded fish videos'},{title:'Analysis results',description:'Saved observations'},{title:'Recently deleted',description:'Restore within seven days'}]} color="#0F3774" paperColor="#EAF2FB" variant="solid" theme="light" size={0.9} openOn="click" layout="spread" draggable={false} tilt={0.12} bounce={0.22} intro/></Suspense></div></section>
    {error&&<p className="form-error">{error}</p>}{busy?<p className="form-note">Loading your storage…</p>:data&&<>
      <div className="portal-section-title section-title-spaced"><div><span className="eyebrow">SAVED VIDEOS</span><h2>Your clips</h2></div></div>
      {data.videos.length===0?<div className="list-empty"><FileVideo size={20}/><span>No saved videos.</span><Link to="/app/upload">Upload a clip</Link></div>:<div className="recent-list">{data.videos.map(video=><div className="recent-row" key={video.id}><FileVideo/><div><strong>{video.filename}</strong><small>{formatBytes(video.fileSizeBytes)} · {new Date(video.createdAt).toLocaleDateString()}</small></div><button className="button button-quiet button-small" onClick={()=>void remove(video.id)}><Trash2 size={14}/> Move to bin</button></div>)}</div>}
      <div className="portal-section-title section-title-spaced"><div><span className="eyebrow">SEVEN-DAY RETENTION</span><h2>Recycle bin</h2></div></div>
      {data.recycleBin.length===0?<div className="list-empty"><CheckCircle2 size={20}/><span>Your recycle bin is empty.</span></div>:<div className="recent-list">{data.recycleBin.map(video=><div className="recent-row" key={video.id}><Trash2/><div><strong>{video.filename}</strong><small>{video.purgeAt?'Permanent deletion '+new Date(video.purgeAt).toLocaleString():'Scheduled for deletion'}</small></div><button className="button button-quiet button-small" onClick={()=>void restore(video.id)}><RotateCcw size={14}/> Restore</button></div>)}</div>}
    </>}
  </div>;
}

export default function AppPortal() {
  const [drawer,setDrawer]=useState(false);const [sidebarCollapsed,setSidebarCollapsed]=useState(()=>{try{return localStorage.getItem('sundu-sidebar-collapsed')==='true';}catch{return false;}});
  const [user,setUser]=useState<User|null>(null);const [loading,setLoading]=useState(true);const [authError,setAuthError]=useState('');const [profileOpen,setProfileOpen]=useState(false);
  const [tanks,setTanks]=useState<Tank[]>([]);const [analyses,setAnalyses]=useState<Analysis[]>([]);const [dataError,setDataError]=useState('');
  const navigate=useNavigate();const location=useLocation();const active=location.pathname==='/app'?'/app/overview':location.pathname;
  async function refreshData(){setDataError('');try{const values=await Promise.all([api.tanks.list(),api.analyses.list()]);setTanks(values[0]);setAnalyses(values[1]);}catch(cause){setDataError(errorMessage(cause));if(cause instanceof ApiError&&cause.status===401)setUser(null);}}
  useEffect(()=>{let alive=true;api.me().then(me=>{if(alive){setUser(me);saveDisplayUser(me);setLoading(false);}}).catch(cause=>{if(alive){setAuthError(errorMessage(cause));setUser(null);setLoading(false);}});return()=>{alive=false;};},[]);
  useEffect(()=>{if(user)void refreshData();},[user?.id]);
  useEffect(()=>{try{localStorage.setItem('sundu-sidebar-collapsed',String(sidebarCollapsed));}catch{/* Storage can be unavailable. */}},[sidebarCollapsed]);
  async function signOut(){try{await api.logout();}catch{/* Clear the local route even if network logout fails. */}sessionStorage.removeItem('sundu-preview-user');setUser(null);navigate('/app/login',{replace:true});}
  if(loading)return <main className="auth-page"><div className="auth-top"><Brand/></div><div className="empty-state compact-empty"><LoaderCircle size={28}/><p>Checking your secure session…</p></div></main>;
  if(!user)return <Navigate to="/app/login" replace state={{from:location.pathname,reason:authError}}/>;
  const toggleSidebar=()=>setSidebarCollapsed(v=>!v);
  return <div className={'app-frame'+(sidebarCollapsed?' sidebar-collapsed':'')}>
    <aside className={'app-sidebar'+(drawer?' drawer-open':'')}><SideNav active={active} user={user} onClose={()=>setDrawer(false)} onCollapse={toggleSidebar} onSignOut={()=>void signOut()}/></aside>
    {drawer&&<button className="drawer-scrim" onClick={()=>setDrawer(false)} aria-label="Close navigation"/>}
    <main className="app-main"><header className="app-topbar"><button className="mobile-menu app-menu-toggle" onClick={()=>setDrawer(true)} aria-label="Open navigation"><Menu/></button>
      <button className="desktop-sidebar-toggle" onClick={toggleSidebar} aria-label={sidebarCollapsed?'Bring sidebar back':'Tuck sidebar away'} aria-pressed={!sidebarCollapsed} title={sidebarCollapsed?'Bring sidebar back':'Tuck sidebar away'}>{sidebarCollapsed?<PanelLeftOpen size={19}/>:<PanelLeftClose size={19}/>}</button>
      <div className="breadcrumb"><span>My space</span><b>/</b><strong>{nav.find(n=>active.startsWith(n.path))?.label||'Overview'}</strong></div>
      <div className="topbar-right"><span className="preview-pill">LIVE ACCOUNT</span><div className={'profile-menu'+(profileOpen?' is-open':'')}>
        <button className="top-avatar" type="button" onClick={()=>setProfileOpen(value=>!value)} aria-label="Open profile menu" aria-haspopup="true" aria-expanded={profileOpen}><span>{user.name.slice(0,1).toUpperCase()}</span></button>
        <div className="profile-dropdown" role="group" aria-label="Account options">
          <div className="profile-details"><strong>{user.name}</strong><span>{user.email}</span></div>
          <button className="profile-signout" type="button" onClick={()=>void signOut()}><LogOut size={16}/> Sign out</button>
        </div>
      </div></div>
    </header>
    {dataError&&<div className="portal-content"><p className="form-error" role="alert">{dataError}</p><button className="button button-quiet button-small" onClick={()=>void refreshData()}><RefreshCw size={14}/> Retry</button></div>}
    <RoutesContent user={user} tanks={tanks} analyses={analyses} onRefresh={()=>void refreshData()} onTankSaved={tank=>{setTanks(old=>[...old,tank]);navigate('/app/overview');}} onTankUpdated={tank=>setTanks(old=>old.map(item=>item.id===tank.id?tank:item))} onTankDeleted={id=>setTanks(old=>old.filter(item=>item.id!==id))} onUploadSaved={()=>{void refreshData();navigate('/app/analysis');}} navigate={navigate}/>
    </main>
  </div>;
}

function RoutesContent({user,tanks,analyses,onRefresh,onTankSaved,onTankUpdated,onTankDeleted,onUploadSaved,navigate}:{user:User;tanks:Tank[];analyses:Analysis[];onRefresh:()=>void;onTankSaved:(tank:Tank)=>void;onTankUpdated:(tank:Tank)=>void;onTankDeleted:(id:string)=>void;onUploadSaved:()=>void;navigate:(path:string)=>void}) {
  const path=useLocation().pathname;
  if(path==='/app'||path==='/app/overview')return <Overview user={user} tanks={tanks} analyses={analyses} onCreate={()=>navigate('/app/tanks')} onRefresh={onRefresh} onTankUpdated={onTankUpdated} onTankDeleted={onTankDeleted}/>;
  if(path==='/app/tanks')return <CreateTank onSaved={onTankSaved}/>;
  if(path==='/app/upload')return <Upload tanks={tanks} onSaved={onUploadSaved}/>;
  if(path==='/app/analysis')return <AnalysisPage analyses={analyses} onRefresh={onRefresh}/>;
  if(path==='/app/detection')return <DetectionPage/>;
  if(path==='/app/notifications')return <NotificationsPage/>;
  if(path==='/app/storage')return <StoragePage/>;
  return <div className="portal-content"><PageHeader eyebrow="MY SPACE" title="Page not found" description="This destination is not available."/></div>;
}
