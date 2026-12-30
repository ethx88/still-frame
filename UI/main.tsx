import { batch, Clipboard, Scroll, type ScrollRef, type ViewRef, Text, View, cleanup, computed, effect, inputModality, keymap, mount, platform, signal } from "nsh";
import { AlertDialog, Input } from "nsh/base";
import { Application, GlobalShortcut, Window } from "nsh/desktop";
import { bridgePort, bridgeToken } from "./connection";
import { Action, Label, Picker, clockText, ink, soft, edge, accent, row, panel } from "./controls";
import { Recorder, type Sources, type StartRequest } from "./capture";
import { Editor } from "./editor";
import type { MotionHandle, MotionReport } from "./source-motion";
import type { SliderSaveKey } from "./editor-controls";

type Page = "record"|"library"|"edit"|"live";
type Phase = "idle"|"starting"|"recording"|"stopping"|"editing"|"error";
type DraftProfile = "draft30" | "motion60";
type Job = { state:"idle"|"running"|"done"|"error"; url?:string; path?:string;
  progress?:number; rev?:string; profile?:DraftProfile; attempt?:string; switchFailure?:{profile:DraftProfile;attempt:string}; requestId?:string; requestSlot?:string; available?:boolean; message?:string; index?:number; lostCount?:number; backend?:"vision"|"swift"|"opencv" };
type Status = { phase:Phase; projectId?:string; project?:any; error?:string; warning?:string|null; sourceUrl?:string;
  export:Job; exportSlot?:string; motionEpoch?:string; preview:Job; waitPreview?:boolean; previewTitleStable?:boolean; previewProfiles?:boolean; transcription?:Job; transcriptionReceipts?:boolean; tracking?:Job };
type ProjectItem = { id:string; title?:string; updatedAt:string; duration:number };
const origin="http://127.0.0.1:"+bridgePort;
const STOP_KEY="mod+shift+2";
const active = (phase?:Phase) => phase==="starting" || phase==="recording" || phase==="stopping";
const rendering = (s:Status|null) =>
  s?.export?.state==="running" || s?.preview?.state==="running" || s?.transcription?.state==="running" || s?.tracking?.state==="running";

class HTTPFailure extends Error {}
// A correlation ID, not a credential. Avoid a browser-only crypto API.
const newRequestId=()=>Array.from({length:4},()=>Math.floor(Math.random()*0x100000000).toString(16).padStart(8,"0")).join("");
const unknownTranscription="Could not confirm local transcription. Reopen this project from Projects before editing.";
const unknownExport="Could not confirm the export. Check the project output before retrying.";
async function request(path:string, payload?:object) {
  const post=payload!==undefined;
  const res=await fetch(origin+"/api/"+path,{
    method:post?"POST":"GET",
    headers:{"X-Stillframe":bridgeToken, "Content-Type":"application/json"},
    ...(post ? {body:JSON.stringify(payload)} : {}),
    signal:AbortSignal.timeout(path==="sources"?30000:12000)
  });
  let data:any;
  try { data=await res.json(); } catch { throw Error("Unexpected response from the local recorder."); }
  if (!res.ok) throw new HTTPFailure(data?.error || "Local recorder error: "+res.status);
  return data;
}
function media(url?:string) {
  return typeof url==="string" && url.startsWith(origin+"/media/") ? url : "";
}
function problem(e:any) {
  return String(e?.message ?? e ?? "Operation failed").split(bridgeToken).join("…").replace(/\s+/g," ").slice(0,560);
}
function outputSize(kind:"mp4"|"gif",aspect:string,resolution:string,fps:string) {
  const rate=kind==="gif"?15:Number(fps);
  if(aspect==="source") return {kind,fps:rate};
  const pixels=Math.min(Number(resolution),kind==="gif"?1080:2160);
  const [a,b]=aspect.split(":").map(Number);
  const scale = a>0 && b>0 ? Math.min(pixels/Math.min(a,b),4096/Math.max(a,b)) : 0;
  const even=(n:number)=>Math.max(64,Math.round(n/2)*2);
  return scale ? { kind, fps:rate, width:even(a*scale), height:even(b*scale) } : {kind,fps:rate};
}
function progress(prefix:string, job?:Job) {
  return prefix + (typeof job?.progress==="number" ? "  "+Math.round(Math.max(0,Math.min(1,job.progress))*100)+"%" : "…");
}
function localDate(text:string) {
  const d=new Date(text);
  if (isNaN(d.getTime())) return "";
  const n=(x:number)=>String(x).padStart(2,"0");
  return d.getFullYear()+"-"+n(d.getMonth()+1)+"-"+n(d.getDate())+"   "+n(d.getHours())+":"+n(d.getMinutes());
}

const PROJECT_BATCH = 24;
const projectName = (item:ProjectItem) => item.title || "Recording "+item.id.slice(0,8);
function openLabel(item:ProjectItem) {
  const title=item.title?.trim();
  return "Open "+(title ? title+" · " : "Recording ")+item.id.slice(0,8);
}
function searchKey(text:string) {
  // Decompose accented letters; Vietnamese đ doesn't decompose into d.
  return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/đ/g,"d");
}

// Exact helper text is for guidance only. Never infer source validity from an error.
type StartKind="display"|"window"|"region";
function startNotice(kind:StartKind|null, error:string) {
  if((kind==="display" || kind==="region") && error==="Màn hình đã chọn không còn kết nối.")
    return error+" Bấm Refresh sources rồi chọn lại màn hình.";
  if(kind==="window" && error==="Không tìm thấy cửa sổ. Hãy chọn lại nguồn quay.")
    return error+" Bấm Refresh sources để cập nhật nguồn.";
  if(kind==="region" && error==="The selected area extends outside this display.")
    return error+" Bấm Refresh sources rồi kiểm tra vùng.";
  return error;
}

function App() {
  const page=signal<Page>("record"), state=signal<Status|null>(null), sources=signal<Sources|null>(null);
  const projects=signal<ProjectItem[]>([]), project=signal<any>(null), id=signal("");
  const pending=signal(""), message=signal(""), failure=signal(""), offline=signal(false);
  const receipt=signal<{path:string}|undefined>();
  const file=()=>receipt()?.path || "";
  const dirty=signal(false), contentDirty=signal(false), previewURL=signal(""), sourceURL=signal("");
  const draftProfile=signal<DraftProfile>("draft30"), draftFailure=signal(0);
  function assignDraft(url:string,job?:Job) {
    batch(()=>{draftProfile.set(url && job?.profile==="motion60" ? "motion60" : "draft30"); previewURL.set(url);});
  }
  const captionNotice=signal(""), srtDraft=signal<object|undefined>();
  // Only an active editor cue-navigation prompt owns this short lock.
  const captionNavigationOwner=signal<object|undefined>();
  function holdCaptionNavigation(owner:object) {
    if(captionNavigationOwner()) return false;
    captionNavigationOwner.set(owner); return true;
  }
  function releaseCaptionNavigation(owner:object) {
    if(captionNavigationOwner()===owner) captionNavigationOwner.set(undefined);
  }
  const sliderKeySave=signal<SliderSaveKey|undefined>();
  const startingPreview=signal(false);
  const delay=signal(0), elapsed=signal(0), summary=signal(""), hotkey=signal(false);
  // Output preferences belong to the session, never to the immutable source.
  const resolution=signal("1080"), fps=signal("30");
  const quality=signal("balanced"), codec=signal("h264");
  const exporting=signal("Exporting");
  function exportMedia(kind:"mp4"|"gif") {
    if (!canEdit() || offline()) return;
    const size=outputSize(kind,project()?.style?.aspect ?? "16:9",resolution(),fps());
    const dimensions=size.width && size.height ? size.width+" × "+size.height : "Source aspect";
    exporting.set("Exporting "+(kind==="gif"?"GIF":codec()==="hevc"?"MP4 / HEVC":"MP4 / H.264")+" · "+dimensions);
    // Defaults are the bridge's H.264/Balanced. GIFs have neither a video codec
    // nor an MP4 quality setting, regardless of the last video export.
    editorAction("export",kind==="gif"?size:{
      ...size, ...(quality()!=="balanced"?{quality:quality()}:{}), ...(codec()!=="h264"?{codec:codec()}:{})
    });
  }
  const phase=computed(()=>state()?.phase ?? "idle");
  const busy=computed(()=>!!pending() || rendering(state()) || !!delay() || active(phase()));
  const transcriptionUnconfirmed=signal(false);
  const editorBusy=()=>busy() || transcriptionUnconfirmed();
  const canEdit=()=>page()==="edit" && !!project() && !editorBusy();
  function canRename() {
    if (canEdit()) return true;
    const s=state();
    return !transcriptionUnconfirmed() && page()==="edit" && !!project() && s?.previewTitleStable===true &&
      s.preview.state==="running" && !pending() && !delay() && !active(phase()) && !contentDirty() &&
      s.export?.state!=="running" && s.tracking?.state!=="running" && s.transcription?.state!=="running";
  }
  const canSave=()=>canEdit() || (canRename() && !contentDirty());
  let mounted=true, polling=false, epoch=0, delayTimer=0;
  let scheduledSave: {projectId:string; edit:unknown; saveKey?:SliderSaveKey; timer:number}|undefined;
  let began=0, closing=false, quitWhenFinished=false, waitPreviewDisabled=false;
  let startingKind:StartKind|null=null;
  // One possible previous draft, not a successful refresh or a cached playable URL.
  // Only a run observed for the current editor can publish a Draft. Keep a
  // rejected run unconfirmed across successive "running" status snapshots.
  let previewRunMatchesEditor=false;
  let ownDraft:{id:string;profile:DraftProfile;attempt:string}|undefined;
  function matchesDraft(s:Status) {
    return !!ownDraft && ownDraft.id===s.projectId && ownDraft.profile===s.preview?.profile &&
      ownDraft.attempt===s.preview.attempt;
  }
  let interruptedDraft:{id:string; project:unknown; slot:string; source:string; url:string; rev:string}|undefined;
  let ownTranscription:{projectId:string;requestId:string;exportSlot:string}|null=null;
  let checkTranscriptionUntil=0;
  function clearTranscription() {
    ownTranscription=null;
    transcriptionUnconfirmed.set(false);
    checkTranscriptionUntil=0;
  }
  const matchesTranscription=(s:Status)=>!!ownTranscription && s?.projectId===ownTranscription.projectId &&
    !!s.transcription && s.transcription.requestId===ownTranscription.requestId &&
    s.transcription.requestSlot===ownTranscription.exportSlot &&
    (s.transcription.state==="running" || s.transcription.state==="done" || s.transcription.state==="error");
  let ownExport:{projectId:string;requestId:string;exportSlot:string}|null=null;
  const matchesExport=(s:Status)=>!!ownExport && s?.projectId===ownExport.projectId &&
    !!s.export && s.export.requestId===ownExport.requestId && s.export.requestSlot===ownExport.exportSlot &&
    (s.export.state==="running" || s.export.state==="done" || s.export.state==="error");

  function report(note:string) { message.set(String(note)); failure.set(""); receipt.set(undefined); }
  function fail(error:any) { failure.set(problem(error)); message.set(""); receipt.set(undefined); }
  function savedPath(path:string) { report("Saved"); receipt.set({path}); }
  let copyRun=0;
  async function copyPath() {
    const copied=receipt();
    if (!copied) return;
    const attempt=++copyRun;
    // A clipboard response belongs to this receipt, not just its path.
    // Leaving the editor or exporting again supersedes it, even for the
    // same project or a repeated filename. Do not undo the clipboard write.
    const current=()=>mounted && receipt()===copied && attempt===copyRun;
    try {
      if (await Clipboard.writeText(copied.path) === "failed") throw Error();
      if (current()) batch(()=>{ failure.set(""); message.set("Path copied"); });
    } catch {
      // The copy operation failed, not the export. Keep the path selectable
      // and available to retry while its receipt is still displayed.
      if (current()) batch(()=>{ failure.set("Copy failed. Select the path in the status bar instead."); message.set(""); });
    }
  }
  function replaceProject(s:Status) {
    if (!s.project || !s.projectId) throw Error("No editable project was returned.");
    cancelScheduledSave();
    id.set(s.projectId); project.set(s.project); dirty.set(false); contentDirty.set(false); sourceURL.set(media(s.sourceUrl));
    ownDraft=undefined; assignDraft(""); page.set("edit");
  }
  function adopt(s:Status, forceProject=false, confirmPreview=true) {
    if (!mounted) return;
    const old=state(), launch=startingKind;
    const transcriptMatch=matchesTranscription(s);
    const sameTranscriptEditor=page()==="edit" && !!id() && s.projectId===id();
    if(ownTranscription && (forceProject || (s.projectId && s.projectId!==ownTranscription.projectId))) clearTranscription();
    else if(transcriptMatch) {
      if(transcriptionUnconfirmed() && s.transcription?.state==="running" && sameTranscriptEditor) report("");
      transcriptionUnconfirmed.set(false);
      if(s.transcription?.state!=="running") clearTranscription();
    }
    const interrupted=offline() ? interruptedDraft : undefined;
    interruptedDraft=undefined;
    const sameEditor=!forceProject && page()==="edit" && s.phase==="editing" && !!s.project &&
      !!s.projectId && s.projectId===id() && s.projectId===old?.projectId && media(s.sourceUrl)===sourceURL();
    const sameRecovery=!!interrupted && s.projectId===interrupted.id &&
      s.exportSlot===interrupted.slot && media(s.sourceUrl)===interrupted.source;
    const canConfirm=sameEditor && !contentDirty() && confirmPreview && (!interrupted || sameRecovery);
    const canRestore=canConfirm && !!interrupted && project()===interrupted.project;
    const matchedProfile = matchesDraft(s);
    const restoredOld = canRestore && !!s.preview?.rev && s.preview.rev===interrupted?.rev &&
      media(s.preview.url)===interrupted?.url;
    const switchFailure=s.preview?.switchFailure;
    const fallback = !!ownDraft && sameEditor && canConfirm && switchFailure?.attempt===ownDraft.attempt &&
      switchFailure.profile===ownDraft.profile && switchFailure.attempt!==old?.preview?.switchFailure?.attempt;
    const validDraft = !s.preview?.attempt || matchedProfile || restoredOld || fallback;
    const previousRunMatches=previewRunMatchesEditor;
    previewRunMatchesEditor=s.preview?.state==="running" && canConfirm && validDraft &&
      (old?.preview?.state!=="running" || previousRunMatches);
    if(s.phase!=="starting") startingKind=null;
    state.set(s); offline.set(false);
    if(active(s.phase)) {
      page.set("live");
      if (s.phase==="recording" && old?.phase!=="recording") {
        began=Date.now(); elapsed.set(0);
      }
    } else if(s.phase==="error" && (old?.phase!=="error" || old.error!==s.error)) {
      const error=s.error || "Recording did not finish.";
      const ownStart=!!launch && old?.phase==="starting" && page()==="live" && !pending() && !!sources();
      page.set("record"); fail(ownStart ? startNotice(launch,error) : error);
    } else if (s.project && s.projectId && (forceProject || s.projectId!==id() || active(old?.phase))) {
      replaceProject(s);
      report(active(old?.phase)?"Recording saved.":"");
    } else if(page()==="live" && !delay()) page.set("record");

    if (s.tracking?.state==="done" && old?.tracking?.state==="running") {
      replaceProject(s); report(s.tracking.message || "Mask tracking finished. Review the rendered preview.");
    }
    const legacyTranscript=!s.transcriptionReceipts || !s.transcription?.requestId;
    if (s.transcription?.state==="done" && sameTranscriptEditor &&
        (transcriptMatch || (legacyTranscript && !ownTranscription && old?.transcription?.state==="running"))) {
      replaceProject(s); report("Captions ready. Review the transcript before export.");
    }
    if (s.preview?.state==="idle") assignDraft("");
    if (!fallback && validDraft && s.preview?.state==="done" && (old?.preview?.state==="running" ||
        (startingPreview() && s.preview.url!==old?.preview?.url))) {
      // Reconnect can deliver a real completed MP4 for the saved project
      // while the editor has a more recent unsaved cut/rate/appearance.
      const url=canConfirm && (old?.preview?.state!=="running" || previousRunMatches)
        ? media(s.preview.url) : "";
      assignDraft(url,s.preview);
      if(url) report(s.preview.profile==="motion60" ? "Motion Draft ready · 60 fps." : "Edited preview ready.");
    }
    if(fallback) {
      assignDraft(media(s.preview.url),s.preview);
      draftFailure.set(draftFailure()+1);
      fail(switchFailure?.profile==="motion60" ? "Motion Draft failed. Previous Draft is still available." :
        "Draft 30 failed. Previous Motion Draft is still available.");
    }
    if(ownExport) {
      if(!matchesExport(s)) {
        const changed=s.projectId!==ownExport.projectId;
        ownExport=null;
        fail(changed ? "Project changed before the export could be confirmed. Check the original project output." : unknownExport);
      } else if(s.export.state==="done") {
        ownExport=null;
        if(s.export.path) savedPath(s.export.path);
        else fail(unknownExport);
      } else if(s.export.state==="error") {
        ownExport=null;
        fail(s.export.message || "Export failed.");
      }
    }
    for (const name of ["preview","transcription","tracking"] as const) {
      if (s[name]?.state==="error" &&
          (name!=="transcription" || (sameTranscriptEditor && (transcriptMatch || (legacyTranscript && !ownTranscription)))) &&
          (old?.[name]?.state!=="error" || (name==="transcription" && transcriptMatch))) {
        // The previous draft URL is no longer served after a failed refresh.
        // Keep the source clock and let the editor return to the original.
        if (name==="preview") {
          if(!validDraft) continue;
          assignDraft("");
          if(matchedProfile) draftFailure.set(draftFailure()+1);
        }
        fail(s[name]?.message || "Processing failed.");
      }
    }
    if(!fallback && validDraft && interrupted && canRestore && s.preview?.state!=="error") {
      const url=s.preview?.state==="done" ? media(s.preview.url) : "";
      const rev=s.preview?.rev;
      // A completed refresh has a new revision and a new URL. Never bring
      // back the old URL unless the authenticated status identifies both.
      const same=rev===interrupted.rev;
      if(url && rev && same===(url===interrupted.url)) {
        assignDraft(url,s.preview);
        report(same ? "Recorder reconnected. Existing draft available." : "Recorder reconnected. New draft available.");
      } else report("Recorder reconnected.");
    }
    if(s.warning && s.warning!==old?.warning) fail("Recording warning: "+s.warning);
    if(quitWhenFinished && !active(s.phase)) {
      quitWhenFinished=false;
      if(s.phase!=="error") Application.quit();
    }
  }
  function canWaitPreview() {
    const current=state();
    return !waitPreviewDisabled && current?.waitPreview === true && current.preview?.state === "running";
  }
  // An old /status response may not undo a more recent mutation.
  async function poll() {
    if (polling || pending() || delay() || !mounted) return;
    const ticket=epoch;
    polling=true;
    try {
      const wait=canWaitPreview();
      let response:Status;
      try {
        response=await request(wait?"status?wait=preview":"status");
      } catch(e) {
        if(!wait || ticket!==epoch || !mounted) throw e;
        // A partial bridge upgrade or unavailable HTTP wait must not
        // prevent ordinary status checks for the remainder of this session.
        waitPreviewDisabled=true;
        response=await request("status");
      }
      if(ticket===epoch && mounted) adopt(response);
    } catch { if(ticket===epoch && mounted) offline.set(true); }
    finally { polling=false; }
  }
  async function work(label:string,job:()=>Promise<void>,keyLevel?:SliderSaveKey) {
    if(pending()) return;
    epoch++;
    interruptedDraft=undefined;
    batch(()=>{pending.set(label); sliderKeySave.set(keyLevel); report("");});
    try { await job(); }
    catch(e) { if(mounted) fail(e); }
    finally {
      if(mounted) {
        batch(()=>{pending.set(""); sliderKeySave.set(undefined);});
        if (canWaitPreview()) void poll();
      }
    }
  }
  function cancelScheduledSave() {
    if(scheduledSave) clearTimeout(scheduledSave.timer);
    scheduledSave=undefined;
  }
  function scheduleSave(edit:unknown,saveKey?:SliderSaveKey) {
    cancelScheduledSave();
    const scheduled=scheduledSave={projectId:id(),edit,saveKey,timer:0};
    scheduled.timer=setTimeout(()=>{
      if(scheduledSave!==scheduled) return;
      scheduledSave=undefined;
      if(mounted && id()===scheduled.projectId && project()===scheduled.edit) saveProject(scheduled.saveKey);
    },1100);
  }
  async function persist() {
    if (!project() || !id() || !dirty()) return;
    const projectId=id(), copy=project();
    // A Save or an operation that flushes this edit consumes its pending
    // autosave even if the result is rejected or the reply is unavailable.
    if(scheduledSave?.projectId===projectId && scheduledSave.edit===copy) cancelScheduledSave();
    const titleOnly=state()?.previewTitleStable===true && !contentDirty();
    const reply=titleOnly
      ? await request("project-title",{projectId,title:copy.title ?? ""})
      : await request("project",{project:copy,projectId});
    if (id()===projectId && project()===copy) { dirty.set(false); contentDirty.set(false); }
    adopt(reply);
  }
  function save() { saveProject(); }
  function saveProject(keyLevel?:SliderSaveKey) {
    if(!canSave() || !dirty()) return;
    void work("Saving",async()=>{
      await persist();
      if(!message() && !failure()) report("Project saved.");
    },keyLevel);
  }
  function update(next:any,saveKey?:SliderSaveKey) {
    if (!canEdit() || !next || next===project()) return;
    project.set(next); dirty.set(true); contentDirty.set(true); ownDraft=undefined; assignDraft(""); report("");
    scheduleSave(next,saveKey);
  }
  function renameTitle(title:string) {
    if(!canRename() || title===(project()?.title ?? "")) return;
    const next={...project(),title};
    if(state()?.previewTitleStable!==true) { update(next); return; }
    project.set(next); dirty.set(true); report("");
    scheduleSave(next);
  }
  const query=signal(""), visibleCount=signal(PROJECT_BATCH);
  let projectList:ScrollRef|undefined;
  const matches=computed(()=>{
    const term=searchKey(query().trim());
    if(!term) return projects();
    // Search only the title and short ID shown on the cards, in bridge order.
    return projects().filter(item=>searchKey(projectName(item)).includes(term) ||
      item.id.slice(0,8).toLowerCase().includes(term));
  });
  const visibleProjects=computed(()=>matches().slice(0,visibleCount()));
  function resultCount() {
    const n=matches().length;
    if(n>visibleCount()) return "Showing "+visibleCount()+" of "+n;
    if(query().trim()) return n===1 ? "1 match" : n+" matches";
    return n===1 ? "1 project" : n+" projects";
  }
  // Tab should continue into newly added rows, not beyond the list.
  let focusProject:ProjectItem|undefined;
  function moreProjects() {
    const count=visibleCount();
    focusProject=inputModality()==="keyboard" && !busy() ? matches()[count] : undefined;
    visibleCount.set(count+PROJECT_BATCH);
  }
  function openMounted(item:ProjectItem,button:ViewRef) {
    if(focusProject!==item) return;
    focusProject=undefined;
    if(page()!=="library" || busy() || inputModality()!=="keyboard") return;
    button.focus();
    button.reveal({vertical:"center",animated:false});
  }
  function searchProjects(value:string) {
    focusProject=undefined;
    visibleCount.set(PROJECT_BATCH); query.set(value);
    if(page()==="library") projectList?.scrollTo({y:0,animated:false});
  }
  // Read local drafts after outstanding work. The caller rechecks at the
  // navigation itself so an old dialog cannot discard newer SRT text.
  async function confirmLeave(from:Page,projectId:string,protectSrt=false) {
    const current=()=>mounted && page()===from && id()===projectId;
    if(!current()) return;
    if(from!=="edit") return current;
    const cue=captionNotice(), draft=protectSrt ? srtDraft() : undefined;
    const unchanged=()=>current() && (!protectSrt || (srtDraft()===draft && captionNotice()===cue));
    if(!cue && !draft) return unchanged;
    const answer=await AlertDialog.show({
      title:cue ? "Discard unapplied caption changes?" : "Discard unimported SRT text?",
      description:cue ? "Stay to finish editing in Text. Continuing leaves saved captions unchanged." +
        (draft ? " It also discards the unimported SRT text." : "") :
        "Stay to review and import the SRT in Text. Continuing discards this text and leaves saved captions unchanged.",
      closeOnEscape:true, closeOnBackdropPress:true,
      actions:[{id:"stay",label:"Stay",role:"cancel"},{id:"discard",label:"Discard and continue",role:"destructive"}]
    });
    if(answer.action==="discard") return unchanged;
  }
  function library() {
    // Web global Mod+O can run before the host's modal key handling.
    if(busy() || captionNavigationOwner()) return;
    const from=page(), projectId=id();
    void work("Loading projects",async()=>{
      await persist();
      const list=await request("projects");
      const leave=await confirmLeave(from,projectId,true);
      if(!leave?.()) return;
      searchProjects(page()==="library" ? query() : "");
      projects.set(list.projects || []); page.set("library");
    });
  }
  function openProject(projectId?:string) {
    if (busy()) return;
    void work(projectId?"Opening project":"Preparing demo",async()=>{
      await persist();
      adopt(await request(projectId?"open":"demo",projectId?{id:projectId}:{}),true);
    });
  }
  function newRecording() {
    if(busy()) return;
    const from=page(), projectId=id();
    void work("Preparing recorder",async()=>{
      await persist();
      const leave=await confirmLeave(from,projectId,true);
      if(!leave?.()) return;
      // Recorder pins its first source on mount. Never seed it from the last session.
      sources.set(null); page.set("record");
    });
  }
  function loadSources() {
    if(busy()) return;
    void work("Reading sources",async()=>{
      try { sources.set(await request("sources")); offline.set(false); }
      catch(e) { sources.set(null); throw e; }
    });
  }
  function start(requestBody:StartRequest,seconds:number,source:string) {
    if(busy() || offline() || page()!=="record") return;
    elapsed.set(0); report("");
    const mic = sources()?.microphones.find(item=>item.id===requestBody.mic)?.name;
    const camera = sources()?.cameras.find(item=>item.id===requestBody.camera)?.name;
    summary.set([source, requestBody.fps+" fps", requestBody.mic ? "Mic: "+(mic || "default"):null,
      requestBody.camera?"Camera: "+(camera || "default"):null, requestBody.systemAudio?"System audio":null].filter(Boolean).join("   ·   "));
    const launch=()=>{
      clearInterval(delayTimer); delay.set(0);
      void work("Starting recorder",async()=>{
        try {
          const reply:Status=await request("start",requestBody);
          if(reply.phase==="starting") {
            startingKind=requestBody.window!==undefined ? "window" : requestBody.region ? "region" : "display";
          }
          adopt(reply);
        } catch(e) {
          // A timeout need not mean a failed start. Query the helper before allowing a retry.
          try { adopt(await request("status")); } catch { offline.set(true); }
          if(!active(phase())) page.set("record");
          throw e;
        }
      });
    };
    epoch++; delay.set(seconds); page.set("live");
    if(!seconds) {launch(); return;}
    delayTimer=setInterval(()=>{
      if(delay()<=1) launch(); else delay.set(delay()-1);
    },1000);
  }
  function cancel() {
    if(!delay()) return;
    clearInterval(delayTimer); delay.set(0); page.set("record"); report("Countdown cancelled.");
  }
  function stop() {
    if(!active(phase()) || phase()==="stopping" || pending()) return;
    void work("Stopping recorder",async()=>{
      try { adopt(await request("stop",{})); }
      catch(e) {
        quitWhenFinished=false;
        try { adopt(await request("status")); } catch { offline.set(true); }
        if(phase()!=="editing") throw e;
      }
    });
  }
  async function sendExport(args:object) {
    const slot=state()?.exportSlot;
    if(!slot) throw Error("Export needs the matching local recorder. Restart Stillframe before retrying.");
    const receipt=ownExport={projectId:id(),requestId:newRequestId(),exportSlot:slot};
    try {
      const reply=await request("export",{...args,...receipt});
      if(!matchesExport(reply)) throw Error(unknownExport);
      adopt(reply);
    } catch(error) {
      // A lost POST response may follow an accepted render. Check once now,
      // or let the existing offline heartbeat recover; never send it again.
      pending.set("Checking export");
      let recovered:Status;
      try { recovered=await request("status"); }
      catch {
        offline.set(true);
        if(error instanceof HTTPFailure) { ownExport=null; throw error; }
        return;
      }
      const rejected=error instanceof HTTPFailure && !matchesExport(recovered);
      if(rejected) ownExport=null;
      adopt(recovered);
      if(rejected) throw error;
    }
  }
  async function sendTranscription(target:string,args:object) {
    const before=state(), slot=before?.exportSlot;
    if(!before?.transcriptionReceipts || !slot) {
      adopt(await request("transcribe",args));
      return;
    }
    if(!target || target!==id() || before.projectId!==target) throw Error("Project changed before transcription.");
    const run=ownTranscription={projectId:target,exportSlot:slot,requestId:newRequestId()};
    try {
      const result:Status=await request("transcribe",{...args,...run});
      if(!matchesTranscription(result)) throw Error(unknownTranscription);
      adopt(result);
      return;
    } catch(error) {
      if(error instanceof HTTPFailure) { clearTranscription(); throw error; }
      if(!mounted || ownTranscription!==run) return;
      try {
        const recovered:Status=await request("status");
        if(!mounted || ownTranscription!==run) return;
        if(matchesTranscription(recovered) || (recovered.projectId && recovered.projectId!==run.projectId)) {
          adopt(recovered);
          return;
        }
      } catch {
        if(!mounted || ownTranscription!==run) return;
        offline.set(true);
      }
      // An idle or unrelated status cannot rule out a request that will
      // arrive later. Block stale edits until a matching receipt or a
      // deliberate reopen (which changes the slot at the bridge).
      transcriptionUnconfirmed.set(true);
      checkTranscriptionUntil=Date.now()+8000;
      throw Error(unknownTranscription);
    }
  }
  function checkMotion(fps:30|60,startUs:number,endUs:number):MotionHandle {
    const pin={projectId:id(),epoch:state()?.motionEpoch,requestId:newRequestId()};
    const result=request("source-motion",{...pin,fps,startUs,endUs}).then(reply=>{
      if (reply?.requestId!==pin.requestId) throw Error("Source motion reply did not match this check.");
      return reply as MotionReport;
    }).catch(error=>{
      if (error instanceof HTTPFailure) throw Error(problem(error));
      throw Error("Could not check this Source. Try again.");
    });
    return {result,cancel:()=>{void request("source-motion/cancel",pin).catch(()=>{});}};
  }
  function requestDraft(profile?:DraftProfile) {
    if(profile==="motion60" && state()?.previewProfiles!==true) return;
    editorAction("preview",profile==="motion60" || draftProfile()==="motion60" ? {profile:profile ?? "draft30"} : {});
  }
  function editorAction(action:"export"|"preview"|"transcribe"|"autozooms"|"captions/export"|"track-mask",args:object={}) {
    if(!canEdit()) return;
    const target=id();
    void work("Updating project",async()=>{
      await persist();
      if(action==="export") {
        if(id()!==target) throw Error("Project changed before export. Check the open project.");
        await sendExport(args); return;
      }
      if(action==="transcribe") { await sendTranscription(target,args); return; }
      if(action==="preview") {
        // The bridge retires the old URL as soon as it accepts a refresh.
        // Keep the current player mounted but block reopening that URL, even
        // while the POST reply is still in flight.
        const profile=(args as {profile?:DraftProfile}).profile;
        ownDraft=profile ? {id:target,profile,attempt:newRequestId()} : undefined;
        const requestBody=ownDraft ? {profile,projectId:target,requestId:ownDraft.attempt} : args;
        startingPreview.set(true);
        try { adopt(await request(action,requestBody)); }
        catch(e) {
          // A lost reply is not a rejection. Only reuse a confirmed draft.
          const before=state(), prior=before?.preview;
          try {
            const recovered:Status=await request("status");
            // A lost reply never establishes ownership of a different slot.
            adopt(recovered,false,!before?.exportSlot || recovered.exportSlot===before.exportSlot);
          } catch {
            const url=previewURL(), source=sourceURL(), slot=before?.exportSlot, rev=prior?.rev;
            if(platform.name==="web" && id()===target && before?.projectId===target &&
               before.phase==="editing" && slot && source && media(before.sourceUrl)===source &&
               url && prior?.state==="done" && media(prior.url)===url && rev) {
              interruptedDraft={id:target,project:project(),slot,source,url,rev};
            }
            batch(()=>{ offline.set(true); assignDraft(""); });
            if(profile) draftFailure.set(draftFailure()+1);
            throw e;
          }
          const current=state();
          const job=current?.preview;
          if(profile) {
            if((current && matchesDraft(current)) || (!!ownDraft && job?.switchFailure?.attempt===ownDraft.attempt)) return;
            draftFailure.set(draftFailure()+1);
            throw e;
          }
          if (job?.state==="running" || (job?.state==="done" && job.url!==prior?.url) ||
              (job?.state==="error" && prior?.state!=="error")) return;
          throw e;
        } finally { startingPreview.set(false); }
        return;
      }
      // Auto from clicks is a server-side edit, even when its computed
      // result is identical. Only an exactly confirmed profiled Web Draft
      // may survive a verified no-op; other replies use the old replacement.
      const prior=action==="autozooms" && platform.name==="web" ? state() : null;
      const model=project(), owner=ownDraft, ticket=epoch;
      const source=sourceURL(), draft=previewURL();
      const currentDraft=!!prior && prior.phase==="editing" && prior.projectId===target &&
        !!prior.project && !!prior.exportSlot && prior.previewProfiles===true &&
        prior.preview.state==="done" && !!prior.preview.rev && !!prior.preview.attempt &&
        prior.preview.profile===draftProfile() && matchesDraft(prior) &&
        !!source && media(prior.sourceUrl)===source && !!draft && media(prior.preview.url)===draft &&
        !dirty() && !contentDirty() && !offline() && !startingPreview() && !rendering(prior) &&
        !transcriptionUnconfirmed() && JSON.stringify(model)===JSON.stringify(prior.project);
      const s=await request(action,args);
      if(action==="captions/export") { savedPath(s.path); return; }
      const unchangedDraft=currentDraft && mounted && page()==="edit" && id()===target &&
        epoch===ticket && project()===model && state()===prior && ownDraft===owner &&
        sourceURL()===source && previewURL()===draft && !dirty() && !contentDirty() &&
        !offline() && !startingPreview() && !transcriptionUnconfirmed() &&
        JSON.stringify(s)===JSON.stringify(prior);
      adopt(s, action==="autozooms" && !unchangedDraft);
      if(action==="autozooms") report("Rebuilt zooms from recorded clicks.");
    });
  }
  async function importSRT(srt:string, current:()=>boolean) {
    if (!canEdit()) return;
    const prior=id(), before=project(), ticket=epoch;
    const here=()=>mounted && page()==="edit" && id()===prior && project()===before;
    try {
      if(before.captions?.length) {
        const answer=await AlertDialog.show({ title:"Replace captions?", closeOnEscape:true,
          description:"The SRT file will replace this project's existing captions." +
            (captionNotice()?" Replacing also discards the current unapplied caption edit.":"") +
            " Import reads SRT timestamps as Source time. An Edited time export belongs with its matching rendered video.",
          actions:[{id:"cancel",label:"Cancel",role:"cancel"},{id:"replace",label:"Replace",role:"destructive"}] });
        if(answer.action!=="replace") return;
      }
      if (!here() || ticket!==epoch || !canEdit() || !current()) return;
      let imported;
      await work("Updating project",async()=>{
        await persist();
        // Saving unrelated edits can take time. Never send a stale replacement.
        if (!here() || !current()) return;
        const s=await request("captions/import",{srt});
        if (!here()) return;
        if (s?.phase!=="editing" || s.projectId!==prior || !Array.isArray(s.project?.captions) || !s.project.captions.length)
          throw Error("Unexpected response from the local recorder.");
        adopt(s,true);
        imported=s.project;
        report("Captions imported.");
      });
      return imported;
    } catch(e) { if(here()) fail(e); }
  }
  async function requestQuit() {
    if(closing) return;
    closing=true;
    try {
      if(delay()) cancel();
      if(active(phase())) {
        const choice=await AlertDialog.show({title:"Stop and quit?",description:"Finish this recording and save it before closing Stillframe.",
          actions:[{id:"stay",label:"Keep recording",role:"cancel"},{id:"quit",label:"Stop and quit"}]});
        if(choice.action==="quit") {
          if(active(phase())) {quitWhenFinished=true;stop();}
          else Application.quit();
        }
        return;
      }
      if(pending()) { fail("Wait for the current request to finish, then quit again."); return; }
      if(rendering(state())) {
        const choice=await AlertDialog.show({title:"Cancel processing and quit?",description:"Processing is still in progress. The current job will be interrupted.",
          actions:[{id:"stay",label:"Keep working",role:"cancel"},{id:"quit",label:"Quit",role:"destructive"}]});
        if(choice.action!=="quit") return;
      }
      if(dirty()) {
        epoch++; pending.set("Saving");
        try { await persist(); }
        catch(e){
          const answer=await AlertDialog.show({title:"Changes could not be saved.",description:problem(e),
            actions:[{id:"stay",label:"Keep editing",role:"cancel"},{id:"discard",label:"Discard changes",role:"destructive"}]});
          if(answer.action!=="discard") return;
        } finally {pending.set("");}
      }
      Application.quit();
    } catch(e) { fail(e); }
    finally {closing=false;}
  }

  cleanup(Application.on("quitRequest",requestQuit));
  keymap.bind("mod+s",save);
  keymap.bind("mod+o",library);
  // A window shortcut consumes Escape before an open dialog can dismiss.
  // Bind once per countdown, not again on every timer tick.
  const countingDown=computed(()=>page()==="live" && delay()>0);
  effect(()=>{
    if(countingDown()) return keymap.bind("escape",cancel,{when:"notEditing"});
  });
  effect(()=>{
    if(phase()!=="recording") return;
    let alive=true;
    GlobalShortcut.register(STOP_KEY,stop).then(ok=>{ if(alive) hotkey.set(ok); else if(ok) GlobalShortcut.unregister(STOP_KEY); }).catch(()=>{});
    const timer=setInterval(()=>elapsed.set((Date.now()-began)/1000),500);
    return ()=>{alive=false;clearInterval(timer); hotkey.set(false); GlobalShortcut.unregister(STOP_KEY);};
  });
  const timer=setInterval(()=>{
    if(offline() || active(phase()) || rendering(state()) || !state() ||
       (transcriptionUnconfirmed() && Date.now()<checkTranscriptionUntil)) void poll();
  },750);
  cleanup(()=>{mounted=false;clearInterval(timer);clearInterval(delayTimer);cancelScheduledSave();});
  void poll();

  const statusLine=computed(()=>{
    const s=state();
    if(offline()) return "Local recorder unavailable. Retrying…";
    if(failure()) return failure();
    if(pending()) return pending()+"…";
    if(transcriptionUnconfirmed() && page()==="edit") return unknownTranscription;
    if(s?.export?.state==="running") return progress(matchesExport(s)?exporting():"Exporting",s.export);
    if(s?.preview?.state==="running") {
      // Fast Draft attempts may legitimately have no measured progress.
      return progress("Rendering preview",s.preview.progress===0 ? undefined : s.preview);
    }
    if(s?.tracking?.state==="running") return s.tracking.backend==="vision" ? "Following mask with Apple Vision…" : s.tracking.backend==="swift" ? "Following mask with Swift…" : "Following mask target locally…";
    if(s?.transcription?.state==="running") return "Transcribing microphone audio locally…";
    if(page()==="edit" && captionNotice()) {
      const status=message() || (dirty() ? "Unsaved changes" : "");
      return captionNotice()+(status ? "   "+status : "");
    }
    if(page()==="edit" && srtDraft()) {
      const status=(message()==="Captions imported." ? "" : message()) || (dirty() ? "Unsaved changes" : "");
      return "SRT not imported. Use Text → Import from text."+(status ? "   "+status : "");
    }
    if(message()) return message();
    if(dirty()) return "Unsaved changes";
    if(page()==="edit") return "All changes saved";
    return state() ? "On this Mac" : "Connecting to local recorder…";
  });
  const jobProgress=computed(()=>{
    const s=state();
    const job=s?.export?.state==="running"?s.export:s?.preview?.state==="running"?s.preview:null;
    return typeof job?.progress==="number"?Math.max(0,Math.min(job.progress,1)):null;
  });
  const title=()=>project()?.title || (id()?"Recording "+id().slice(0,8):"");
  const liveTitle=()=>delay()?"Recording starts in":phase()==="recording"?"Recording":phase()==="stopping"?"Saving recording…":"Starting recorder…";
  const sourceSize=()=>project()?.style?.aspect==="source";
  return (
    <Window id="main" title="Stillframe" closeOnPress={false} onClosePress={requestQuit}
      defaultSize={{width:1180,height:748}} minSize={{width:1000,height:660}}>
      <View style={{flex:1,backgroundColor:"#101115"}}>
        <View style={{...row,gap:8,paddingHorizontal:16,height:60,borderBottomWidth:1,borderColor:"#272831"}}>
          <View style={{height:22,width:22,borderRadius:7,borderWidth:2,borderColor:ink,alignItems:"center",justifyContent:"center"}}>
            <View style={{height:10,width:10,borderRadius:5,backgroundColor:accent}}/>
          </View>
          <Text style={{fontWeight:650,fontSize:17,letterSpacing:-.4,color:ink}}>Stillframe</Text>
          <If when={page()==="edit"}>
            <View style={{flex:1,marginLeft:10}}>
              <Input testID="project-title" accessibilityLabel="Project title" placeholder="Recording title"
                autoCorrect={false} readonly={!canRename()} maxLength={80}
                value={project()?.title || ""} onChange={({value})=>renameTitle(value)}
                style={{fontSize:13,fontWeight:550,color:ink,height:32,paddingHorizontal:10,backgroundColor:"#1d1e24",borderRadius:7}}/>
            </View>
            <Action label="Save" testID="save" disabled={!canSave() || !dirty()} run={save}/>
            <View style={{width:1,height:22,backgroundColor:edge,marginHorizontal:2}}/>
            <If when={!sourceSize()} else={<Label text="Source aspect"/>}>
              <Picker testID="resolution" label="Export resolution" width={96} value={resolution()} onChange={resolution.set} disabled={busy()}
                items={[{title:"720p",value:"720"},{title:"1080p",value:"1080"},{title:"2160p",value:"2160"}]}/>
            </If>
            <Picker testID="export-fps" label="MP4 frame rate" visualContext="MP4" width={92} value={fps()} onChange={fps.set} disabled={busy()}
              items={[{title:"24 fps",value:"24"},{title:"30 fps",value:"30"},{title:"60 fps",value:"60"}]}/>
            <Picker testID="export-codec" label="MP4 video codec" width={92} value={codec()} onChange={codec.set} disabled={busy()}
              items={[{title:"H.264",value:"h264"},{title:"HEVC",value:"hevc"}]}/>
            <Picker testID="export-quality" label="MP4 quality" width={114} value={quality()} onChange={quality.set} disabled={busy()}
              items={[{title:"Draft",value:"draft"},{title:"Balanced",value:"balanced"},{title:"High",value:"high"}]}/>
            <View style={{width:1,height:22,backgroundColor:edge,marginHorizontal:2}}/>
          </If>
          <If when={page()!=="edit"}><View style={{flex:1}}/></If>
          <If when={page()!=="live"}>
            <If when={page()==="record" || page()==="library"}>
              <Action label="Open demo" testID="demo" run={()=>openProject()} disabled={busy()} hint="Open a synthetic recording without capturing your screen."/>
            </If>
            <If when={page()!=="library"}>
              <Action label="Projects" run={library} disabled={busy()} testID="projects"/>
            </If>
            <If when={page()!=="record"}>
              <Action label="New recording" run={newRecording} disabled={busy()}/>
            </If>
          </If>
        </View>
        <If when={page()==="record" || page()==="live"}>
          <View style={{flex:1,display:page()==="record" ? "flex":"none"}}>
            <Recorder sources={sources()} disabled={busy() || !state() || offline()} loadSources={loadSources} start={start}/>
          </View>
        </If>
        <If when={page()==="library"}>
          <View style={{flex:1,width:"100%",maxWidth:900,alignSelf:"center",padding:24,gap:18}}>
            <View style={{...row,gap:10}}>
              <Text role="header" style={{fontSize:23,fontWeight:650,color:ink}}>Projects</Text>
              <View style={{flex:1}}><Label text={resultCount()}/></View>
              <Input testID="project-search" accessibilityLabel="Search projects by title or short ID"
                placeholder="Search by title or short ID" value={query()} autoCorrect={false}
                onChange={({value})=>searchProjects(value)}
                style={{width:300,height:34,fontSize:14,color:ink,paddingHorizontal:12,backgroundColor:"#25262e",borderRadius:8}}/>
              <Action label="Clear search" testID="clear-search" run={()=>searchProjects("")} disabled={!query()}/>
              <Action label="Refresh" run={library} disabled={busy()}/>
            </View>
            <Scroll ref={projectList} testID="project-list" style={{flex:1}} contentStyle={{gap:8,paddingBottom:18}}>
              <If when={!projects().length}>
                <Text style={{color:soft,fontSize:14}}>No projects yet. Start a recording or open the demo.</Text>
              </If>
              <If when={projects().length>0 && !matches().length}>
                <Text style={{color:soft,fontSize:14}}>No matching projects. Try a different title or short ID.</Text>
              </If>
              <Each of={visibleProjects()} key={item=>item.id}>{(item)=>
                <View style={{...panel,...row,padding:16,gap:20}}>
                  <View style={{flex:1,gap:6}}>
                    <Text style={{color:ink,fontSize:15,fontWeight:600,numberOfLines:1}}>{projectName(item())}</Text>
                    <Label text={localDate(item().updatedAt)+"   ·   "+item().id.slice(0,8)}/>
                  </View>
                  <Text style={{color:soft,fontVariant:"tabular-nums",fontSize:13}}>{clockText(item().duration)}</Text>
                  <Action label="Open" accessibilityLabel={openLabel(item())} testID={"open-"+item().id}
                    buttonRef={button=>openMounted(item(),button)} run={()=>openProject(item().id)} disabled={busy()}/>
                </View>
              }</Each>
              <If when={matches().length>visibleCount()}>
                <Action label="Show more" testID="more-projects" run={moreProjects}/>
              </If>
            </Scroll>
          </View>
        </If>
        <If when={page()==="live"}>
          <View style={{flex:1,gap:24,alignItems:"center",justifyContent:"center",paddingHorizontal:40}}>
            <View style={{...row,gap:10}}>
              <View style={{width:10,height:10,borderRadius:5,backgroundColor:phase()==="recording"?accent:"#c1c5d3"}}/>
              <Text role="header" style={{color:ink,fontSize:20,fontWeight:600}}>{liveTitle()}</Text>
            </View>
            <Text role="timer" style={{fontSize:62,fontWeight:620,fontVariant:"tabular-nums",color:ink}}>{delay()?String(delay()):clockText(elapsed())}</Text>
            <Text style={{fontSize:15,numberOfLines:2,textAlign:"center",color:soft}}>{summary()}</Text>
            <If when={delay()>0} else={
              <Action testID="stop" label="Stop recording" run={stop} strong large disabled={!!pending() || !active(phase()) || phase()==="stopping"}/>
            }>
              <Action testID="cancel" label="Cancel countdown" large run={cancel}/>
            </If>
            <If when={phase()==="recording"}>
              <Label text={hotkey()?"Stop from any app with "+keymap.label(STOP_KEY)+" or the menu bar.":"You can also stop from the menu bar."}/>
              <Action label="Minimize window" run={()=>Window.get("main")?.minimize()}/>
            </If>
          </View>
        </If>
        <If when={page()==="edit" && !!project()}>
          <Each of={id()?[id()]:[]}>{()=>
            <Editor project={project} report={report} update={update} busy={editorBusy} sliderKeySave={sliderKeySave} captionNotice={captionNotice.set} srtDraft={srtDraft.set}
              holdCaptionNavigation={holdCaptionNavigation} releaseCaptionNavigation={releaseCaptionNavigation}
              videoURL={sourceURL} previewURL={previewURL} previewMedia={requestDraft}
              draftProfile={draftProfile} draftFailure={draftFailure} motionDraftSupported={()=>state()?.previewProfiles===true}
              motionIdentity={()=>state()?.motionEpoch || ""} checkMotion={checkMotion}
              previewPending={()=>transcriptionUnconfirmed() || startingPreview() || state()?.preview?.state==="running"}
              exportMedia={exportMedia} exportUnavailable={offline}
              trackMask={(index:number,anchor?:number)=>editorAction("track-mask",{index,anchor,projectId:id()})}
              tracking={()=>state()?.tracking || {state:"idle"}}
              regenerateZooms={()=>editorAction("autozooms")}
              canTranscribe={()=>!!project()?.mic && !!state()?.transcription?.available}
              transcribe={()=>editorAction("transcribe",{language:"auto"})}
              importSRT={importSRT} exportSRT={()=>editorAction("captions/export")} />
          }</Each>
        </If>
        <If when={jobProgress()!==null}>
          <View testID="render-progress" role="progressbar" accessibilityLabel="Render progress"
            style={{height:3,backgroundColor:edge}}>
            <View style={{height:3,backgroundColor:accent,width:(String((jobProgress()??0)*100)+"%") as `${number}%`}}/>
          </View>
        </If>
        <View style={{...row,gap:10,paddingHorizontal:20,minHeight:39,borderTopWidth:1,borderColor:edge}}>
          <View style={{width:7,height:7,borderRadius:4,backgroundColor:offline() || failure()?accent:busy()?"#eec272":state()?"#66cfab":soft}}/>
          <Text testID="status" accessibilityLiveRegion="polite"
            style={{fontSize:12,color:offline() || failure()?"#ffb09d":soft,flex:1,numberOfLines:2,userSelect:"text"}}>
            {statusLine()+(file()?"   "+file():"")}
          </Text>
          <If when={!!file()}><Action label="Copy path" run={copyPath}/></If>
          <If when={!!failure() && failure().length>88}>
            <Action label="Details" run={()=>{void AlertDialog.show({title:"Stillframe",description:failure(),actions:[{id:"close",label:"OK"}]}).catch(()=>{});}}/>
          </If>
          <If when={page()==="edit" && !file() && !failure() && !busy()}>
            <Text style={{fontSize:11,color:soft}}>
              {(codec()==="hevc"?"HEVC requires libx265.   ":"")+"MP4: "+(codec()==="hevc"?"HEVC":"H.264")+" · "+quality()+"   /   GIF: 15 fps · silent"}
            </Text>
          </If>
          <If when={page()==="record" && !!project() && !busy()}>
            <Action label="Back to editor" run={()=>{report("");page.set("edit");}} hint={title()}/>
          </If>
        </View>
      </View>
    </Window>
  );
}
mount(App);
