import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Activity, ArrowLeft, Bell, ChartNoAxesCombined, Check, ChevronDown, CircleHelp, FileVideo, Fish, HardDrive, LayoutDashboard, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Plus, ShieldCheck, UploadCloud, X } from 'lucide-react';
import Brand from '../components/Brand';
const Folder = lazy(() => import('../components/reactbits/Folder'));
import { mockApi, type Tank, type UploadDraft } from '../lib/mockApi';

const nav = [
  { label: 'Overview', path: '/app/overview', icon: LayoutDashboard },
  { label: 'Create tank', path: '/app/tanks', icon: Plus },
  { label: 'Upload', path: '/app/upload', icon: UploadCloud },
  { label: 'Analysis', path: '/app/analysis', icon: Activity },
  { label: 'Detection', path: '/app/detection', icon: ChartNoAxesCombined },
  { label: 'Notifications', path: '/app/notifications', icon: Bell },
  { label: 'Storage', path: '/app/storage', icon: HardDrive },
];

function usePreviewUser() {
  return useMemo(() => {
    try { return JSON.parse(sessionStorage.getItem('sundu-preview-user') || 'null') as { name: string; email: string } | null; }
    catch { return null; }
  }, []);
}

export function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const navigate = useNavigate();
  const [name, setName] = useState(''); const [email, setEmail] = useState(''); const [password, setPassword] = useState(''); const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  const signup = mode === 'signup';
  async function submit(e: FormEvent) {
    e.preventDefault(); setError('');
    if (!email.includes('@') || password.length < 8 || (signup && !name.trim())) { setError('Enter a valid email, a password with at least 8 characters, and your name when signing up.'); return; }
    setBusy(true);
    try { await mockApi.previewSignIn(name.trim() || email.split('@')[0], email); navigate('/app/overview'); }
    finally { setBusy(false); }
  }
  return <main className="auth-page"><div className="auth-top"><Brand/><Link to="/" className="back-home"><ArrowLeft size={15}/> Back to Sundu</Link></div><div className="auth-layout"><div className="auth-story"><span className="eyebrow">A calmer way to keep watch</span><h1>Care starts<br/>with <em>noticing.</em></h1><p>Bring your fish videos, observations and care history together in one place.</p><div className="auth-fish"><Fish size={110} strokeWidth={.8}/><span className="auth-bubble bubble-a"/><span className="auth-bubble bubble-b"/></div></div><div className="auth-panel">
  <form className="auth-card" onSubmit={submit}><span className="eyebrow">SUNDU / YOUR SPACE</span><h2>{signup ? 'Create your account' : 'Welcome back'}</h2><p>{signup ? 'Start keeping a clearer record of your fish.' : 'Sign in to continue to your fish-care space.'}</p>{signup && <label>Your name<input value={name} onChange={e=>setName(e.target.value)} placeholder="How should we call you?" autoComplete="name"/></label>}<label>Email address<input type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" required/></label><label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="At least 8 characters" autoComplete={signup?'new-password':'current-password'} required/></label>{error && <p className="form-error">{error}</p>}<button className="button button-primary auth-submit" disabled={busy}>{busy ? 'Opening your space…' : signup ? 'Create account' : 'Sign in'} <span>→</span></button><div className="auth-switch">{signup ? 'Already have an account?' : 'New to Sundu?'} <Link to={signup?'/app/login':'/app/signup'}>{signup?'Sign in':'Create an account'}</Link></div><div className="preview-disclaimer"><ShieldCheck size={14}/> Preview interface only. Credentials are not sent to a server.</div></form></div></div></main>;
}

function SideNav({ active, onClose, onCollapse }: { active: string; onClose: ()=>void; onCollapse: ()=>void }) {
  const user = usePreviewUser();
  const navigate = useNavigate();
  return <><div className="app-sidebar-head"><Brand/><div className="sidebar-head-actions"><button className="sidebar-collapse" onClick={onCollapse} aria-label="Tuck sidebar away" title="Tuck sidebar away"><PanelLeftClose size={18}/></button><button className="sidebar-close" onClick={onClose} aria-label="Close menu"><X/></button></div></div><div className="sidebar-user"><div className="avatar">{(user?.name || 'G').slice(0,1).toUpperCase()}</div><div><strong>{user?.name || 'Guest fishkeeper'}</strong><small>My fish-care space</small></div><ChevronDown size={15}/></div><div className="sidebar-label">WORKSPACE</div><nav className="app-nav">{nav.map(item=>{const Icon=item.icon;return <Link key={item.path} to={item.path} onClick={onClose} className={active===item.path?'active':''}><Icon size={18}/><span>{item.label}</span></Link>;})}</nav><div className="sidebar-help"><div className="help-icon"><CircleHelp size={18}/></div><strong>Need a hand?</strong><p>Your video should show the fish clearly for a useful observation.</p><a href="/#solution">How Sundu works ↗</a></div><button className="sidebar-logout" onClick={()=>{sessionStorage.removeItem('sundu-preview-user');navigate('/app/login');}}><LogOut size={17}/> Sign out</button></>;
}

function Overview({ tanks, uploads, onCreate }: { tanks: Tank[]; uploads: UploadDraft[]; onCreate: ()=>void }) {
  return <div className="portal-content"><div className="portal-welcome-panel"><div className="portal-welcome"><div><span className="eyebrow">YOUR AQUARIUM SPACE</span><h1>A little more <em>understanding.</em></h1><p>Keep your tanks, video observations and care notes together.</p></div></div></div><div className="portal-section-title"><div><span className="eyebrow">OVERVIEW</span><h2>Your tanks</h2></div><button className="button button-primary button-small" onClick={onCreate}><Plus size={16}/> Create tank</button></div>{tanks.length===0 ? <div className="empty-state"><div className="empty-art"><Fish size={48}/></div><h3>Your first tank starts here.</h3><p>Create a tank to organise your fish and link future video uploads to it.</p><button className="button button-primary" onClick={onCreate}>Create your first tank <ArrowLeft className="rotate-180" size={16}/></button></div> : <div className="tank-grid">{tanks.map(t=><article className="tank-card" key={t.id}><div className="tank-card-icon"><Fish size={24}/></div><span className="tank-status">YOUR TANK</span><h3>{t.name}</h3><p>{t.fishCount} {t.fishCount===1?'fish':'fish'}{t.volume?` · ${t.volume} L`:''}</p><div className="tank-meta">{t.temperature?`Water temperature ${t.temperature}°C`:'Temperature not added'}</div><Link to="/app/upload">Upload a video <span>→</span></Link></article>)}</div>}<div className="portal-section-title section-title-spaced"><div><span className="eyebrow">RECENT ACTIVITY</span><h2>Recent uploads</h2></div><Link to="/app/analysis" className="text-link">View all <ArrowLeft className="rotate-180" size={15}/></Link></div>{uploads.length===0?<div className="list-empty"><FileVideo size={20}/><span>No videos uploaded yet.</span><Link to="/app/upload">Upload your first clip</Link></div>:<div className="recent-list">{uploads.slice(0,4).map(u=><div className="recent-row" key={u.id}><FileVideo/><div><strong>{u.filename}</strong><small>{new Date(u.createdAt).toLocaleString()}</small></div><span className="status-chip">Received in preview</span></div>)}</div>}</div>;
}

function CreateTank({ onSaved }: { onSaved: (tank: Tank)=>void }) {
  const [name,setName]=useState(''); const [fishCount,setFishCount]=useState('1'); const [volume,setVolume]=useState(''); const [temperature,setTemperature]=useState(''); const [error,setError]=useState('');
  async function submit(e:FormEvent){e.preventDefault();const count=Number(fishCount);if(!name.trim()||!Number.isInteger(count)||count<1||count>100){setError('Enter a tank name and a fish count between 1 and 100.');return;}const tank=await mockApi.createTank({name:name.trim(),fishCount:count,volume:volume?Number(volume):undefined,temperature:temperature?Number(temperature):undefined});onSaved(tank);}
  return <div className="portal-content"><div className="portal-section-title"><div><span className="eyebrow">TANK DETAILS</span><h1>Create a tank</h1><p>Give your aquarium a name and add the details you know.</p></div></div><form className="portal-form" onSubmit={submit}><label>Tank name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Living room aquarium" required/></label><div className="form-two"><label>Number of fish<input type="number" min="1" max="100" value={fishCount} onChange={e=>setFishCount(e.target.value)} required/></label><label>Water volume (litres)<input type="number" min="1" value={volume} onChange={e=>setVolume(e.target.value)} placeholder="Optional"/></label></div><label>Water temperature (°C)<input type="number" min="0" max="40" step="0.1" value={temperature} onChange={e=>setTemperature(e.target.value)} placeholder="Optional"/></label>{error&&<p className="form-error">{error}</p>}<div className="form-actions"><Link to="/app/overview" className="button button-quiet">Cancel</Link><button className="button button-primary">Save tank <Check size={16}/></button></div><p className="form-note">Preview mode: these details are saved in this browser only.</p></form></div>;
}

function Upload({ tanks, onSaved }: { tanks: Tank[]; onSaved:(upload:UploadDraft)=>void }) {
  const inputRef=useRef<HTMLInputElement>(null);const [file,setFile]=useState<File|null>(null);const [view,setView]=useState<'side'|'top'>('side');const [tankId,setTankId]=useState(tanks[0]?.id||'');const [error,setError]=useState('');const [seenBefore,setSeenBefore]=useState(false);const [fishName,setFishName]=useState('');
  function select(f:File|undefined){
    setError('');
    if(!f)return;
    const ext=f.name.toLowerCase().split('.').pop();
    const validType=['video/mp4','video/quicktime','video/webm'].includes(f.type) || ['mp4','mov','webm'].includes(ext || '');
    if(!validType){setError('Choose an MP4, MOV or WebM video.');return;}
    if(f.size>50*1024*1024){setError('The file must be 50 MB or smaller.');return;}
    const probe=document.createElement('video');
    const objectUrl=URL.createObjectURL(f);
    probe.preload='metadata';
    probe.onloadedmetadata=()=>{
      URL.revokeObjectURL(objectUrl);
      if(!Number.isFinite(probe.duration)||probe.duration<3){setFile(null);setError('Choose a video that is at least 3 seconds long.');return;}
      if(probe.duration>60){setFile(null);setError('The video must be 60 seconds or shorter.');return;}
      setFile(f);
    };
    probe.onerror=()=>{URL.revokeObjectURL(objectUrl);setFile(null);setError('This video could not be read. Try another MP4, MOV or WebM clip.');};
    probe.src=objectUrl;
  }
  async function submit(e:FormEvent){e.preventDefault();setError('');if(!file){setError('Choose a valid video first.');return;}if(!tankId){setError('Create or choose a tank before uploading.');return;}const u=await mockApi.saveUpload({filename:file.name,size:file.size,view,tankId,fishName:fishName.trim()||undefined,seenBefore});onSaved(u);}
  return <div className="portal-content"><div className="portal-section-title"><div><span className="eyebrow">VIDEO OBSERVATION</span><h1>Upload a video</h1><p>Choose a clear clip of your fish. Sundu works with uploaded footage, not a live camera.</p></div></div>{tanks.length===0&&<div className="upload-tank-notice"><div className="upload-tank-notice-icon"><Fish size={25}/></div><div className="upload-tank-notice-copy"><span className="eyebrow">ONE QUICK SETUP</span><strong>Create a tank first</strong><p>Your upload needs to be linked to an aquarium. Set up your tank before adding a video.</p><Link to="/app/tanks">Create tank <ArrowLeft className="rotate-180" size={16}/></Link></div></div>}<form className="upload-layout" onSubmit={submit}><div><button type="button" className={`dropzone ${file?'has-file':''}`} onClick={()=>inputRef.current?.click()} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();select(e.dataTransfer.files[0]);}}><input ref={inputRef} type="file" accept="video/mp4,video/quicktime,video/webm" hidden onChange={e=>select(e.target.files?.[0])}/>{file?<><div className="drop-icon"><Check size={25}/></div><strong>{file.name}</strong><span>{(file.size/1024/1024).toFixed(1)} MB · Ready to add</span><small>Click to choose a different video</small></>:<><div className="drop-icon"><UploadCloud size={28}/></div><strong>Drop your video here</strong><span>or browse files from your device</span><small>MP4, MOV or WebM · Up to 50 MB · Up to 60 seconds</small></>}</button><label className="toggle-row"><span><strong>Have you analysed this fish before?</strong><small>Helps organise repeat observations in your history.</small></span><input type="checkbox" checked={seenBefore} onChange={e=>setSeenBefore(e.target.checked)}/></label></div><div className="upload-details"><label>Fish name (optional)<input value={fishName} onChange={e=>setFishName(e.target.value)} placeholder="e.g. Sundu"/></label><label>Choose a tank<select value={tankId} onChange={e=>setTankId(e.target.value)}><option value="">Select a tank</option>{tanks.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label><fieldset><legend>Camera view</legend><div className="view-choice"><button type="button" className={view==='side'?'selected':''} onClick={()=>setView('side')}><span className="view-diagram side-view"/>Side view</button><button type="button" className={view==='top'?'selected':''} onClick={()=>setView('top')}><span className="view-diagram top-view"/>Top view</button></div><small>Vertical position indicators are available for side-view footage only.</small></fieldset><div className="upload-disclaimer"><ShieldCheck size={16}/> Clips are checked for format, size and readability before analysis.</div>{error&&<p className="form-error">{error}</p>}<button className="button button-primary upload-submit" disabled={!file||!tanks.length}>Continue <ArrowLeft className="rotate-180" size={16}/></button><p className="form-note">Preview mode: this step records the upload details locally. It does not run AI inference yet.</p></div></form></div>;
}

function SimplePage({title,eyebrow,description,icon:Icon,children}:{title:string;eyebrow:string;description:string;icon:typeof Activity;children?:ReactNode}){return <div className="portal-content"><div className="portal-section-title"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div></div>{children||<div className="empty-state compact-empty"><div className="empty-art"><Icon size={42}/></div><h3>Nothing here yet.</h3><p>Once you upload and analyse real videos, your {title.toLowerCase()} will appear here.</p><Link className="button button-primary" to="/app/upload">Upload a video <ArrowLeft className="rotate-180" size={16}/></Link></div>}</div>}


function StoragePage() {
  return (
    <div className="portal-content">
      <div className="portal-section-title">
        <div>
          <span className="eyebrow">YOUR VIDEO LIBRARY</span>
          <h1>Storage</h1>
          <p>Keep uploaded clips and saved observations together.</p>
        </div>
      </div>

      <section className="storage-folder-card">
        <div className="storage-folder-copy">
          <span className="eyebrow">SUNDU LIBRARY</span>
          <h2>Your videos,<br /><em>neatly kept.</em></h2>
          <p>
            Open the folder to explore how Sundu will organise your original clips,
            analysis results and care notes.
          </p>
          <span className="storage-preview-note">Interactive preview · Storage controls are not connected yet</span>
        </div>
        <div className="storage-folder-stage">
          <Suspense fallback={<div className="storage-folder-placeholder" aria-hidden="true" />}>
            <Folder
            label="My storage"
            items={[
              { title: 'Original clips', description: 'Uploaded fish videos' },
              { title: 'Analysis results', description: 'Saved observations' },
              { title: 'Care notes', description: 'Tank history and notes' }
            ]}
            color="#0F3774"
            paperColor="#EAF2FB"
            variant="solid"
            theme="light"
            size={0.9}
            openOn="click"
            layout="spread"
            draggable={false}
            tilt={0.12}
            bounce={0.22}
              intro
            />
          </Suspense>
        </div>
      </section>
    </div>
  );
}

export default function AppPortal() {
  const [drawer,setDrawer]=useState(false);
  const [sidebarCollapsed,setSidebarCollapsed]=useState(()=>{
    try{return localStorage.getItem('sundu-sidebar-collapsed')==='true';}catch{return false;}
  });
  const [tanks,setTanks]=useState<Tank[]>([]);
  const [uploads,setUploads]=useState<UploadDraft[]>([]);
  const navigate=useNavigate();const location=useLocation();const user=usePreviewUser();const active=location.pathname==='/app'?'/app/overview':location.pathname;
  useEffect(()=>{mockApi.listTanks().then(setTanks);mockApi.listUploads().then(setUploads);},[]);
  useEffect(()=>{try{localStorage.setItem('sundu-sidebar-collapsed',String(sidebarCollapsed));}catch{/* Storage can be unavailable in private browsing. */}},[sidebarCollapsed]);
  if(!user)return <Navigate to="/app/login" replace/>;
  const toggleSidebar=()=>setSidebarCollapsed(value=>!value);
  return <div className={'app-frame'+(sidebarCollapsed?' sidebar-collapsed':'')}>
    <aside className={'app-sidebar'+(drawer?' drawer-open':'')}>
      <SideNav active={active} onClose={()=>setDrawer(false)} onCollapse={toggleSidebar}/>
    </aside>
    {drawer&&<button className="drawer-scrim" onClick={()=>setDrawer(false)} aria-label="Close navigation"/>}
    <main className="app-main">
      <header className="app-topbar">
        <button className="mobile-menu app-menu-toggle" onClick={()=>setDrawer(true)} aria-label="Open navigation"><Menu/></button>
        <button className="desktop-sidebar-toggle" onClick={toggleSidebar} aria-label={sidebarCollapsed?'Bring sidebar back':'Tuck sidebar away'} aria-pressed={!sidebarCollapsed} title={sidebarCollapsed?'Bring sidebar back':'Tuck sidebar away'}>
          {sidebarCollapsed?<PanelLeftOpen size={19}/>:<PanelLeftClose size={19}/>}
        </button>
        <div className="breadcrumb"><span>My space</span><b>/</b><strong>{nav.find(n=>active.startsWith(n.path))?.label||'Overview'}</strong></div>
        <div className="topbar-right"><span className="preview-pill">PREVIEW</span><div className="top-avatar">{user.name.slice(0,1).toUpperCase()}</div></div>
      </header>
      <RoutesContent tanks={tanks} uploads={uploads} setTanks={setTanks} setUploads={setUploads} navigate={navigate}/>
    </main>
  </div>;
}

function RoutesContent({tanks,uploads,setTanks,setUploads,navigate}:{tanks:Tank[];uploads:UploadDraft[];setTanks:(v:Tank[])=>void;setUploads:(v:UploadDraft[])=>void;navigate:(path:string)=>void}){
  const loc=useLocation();const path=loc.pathname;
  if(path==='/app'||path==='/app/overview')return <Overview tanks={tanks} uploads={uploads} onCreate={()=>navigate('/app/tanks')}/>;
  if(path==='/app/tanks')return <CreateTank onSaved={t=>{setTanks([...tanks,t]);navigate('/app/overview');}}/>;
  if(path==='/app/upload')return <Upload tanks={tanks} onSaved={u=>{setUploads([u,...uploads]);navigate('/app/analysis');}}/>;
  if(path==='/app/analysis')return <SimplePage title="Analysis" eyebrow="VIDEO RESULTS" description="Review processing sessions and annotated videos." icon={Activity}>{uploads.length?<div className="recent-list">{uploads.map(u=><div className="recent-row" key={u.id}><FileVideo/><div><strong>{u.filename}</strong><small>Upload received · Preview only · {u.view} view{u.fishName ? ` · ${u.fishName}` : ''}{u.seenBefore ? ' · Previously analysed' : ''}</small></div><span className="status-chip">Not analysed</span></div>)}</div>:undefined}</SimplePage>;
  if(path==='/app/detection')return <SimplePage title="Detection" eyebrow="OBSERVED EVENTS" description="Review possible stress indicators across your fish and uploaded clips." icon={ChartNoAxesCombined}/>;
  if(path==='/app/notifications')return <SimplePage title="Notifications" eyebrow="UPDATES & ALERTS" description="Important observations and application updates will be collected here." icon={Bell}/>;
  if(path==='/app/storage')return <StoragePage/>;
  return <SimplePage title="Page not found" eyebrow="MY SPACE" description="This destination is not available." icon={CircleHelp}/>;
}
