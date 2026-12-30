from __future__ import annotations
import argparse, concurrent.futures, hashlib, json, math, os, re, shutil, subprocess, sys, threading, wave, uuid
from pathlib import Path
APP_DIR = Path(sys.executable).resolve().parents[1] if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR/'src'))
import bcstm, loop_expand, ffmpeg_tools, tag_backend
import native_bcstm
from records import load_inventory, resolve_title
from path_safety import output_inside_input
DATABASE=APP_DIR/'data'/'psmd_tracks.json'; LOOP_DIR=APP_DIR/'data'/'loops'
ARTIST='スパイク・チュンソフト'; ALBUM='ポケモン超不思議のダンジョン オリジナル・サウンドトラック'; GENRE='Soundtrack'
COMPOSER_JA='いとうけいすけ,川越康弘,村上徳子'; COMPOSER_EN='Keisuke Ito,Yasuhiro Kawagoe,Noriko Murakami'
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)
def emit(kind, **payload):
    if hasattr(sys.stdout,'reconfigure'): sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    print(kind+' '+json.dumps(payload,ensure_ascii=False),flush=True)
def language_titles(lang):
    d={}
    f=APP_DIR/'data'/'Language'/f'{lang}.txt'
    if f.is_file():
        for line in f.read_text(encoding='utf-8-sig').splitlines():
            if '→' in line:
                a,b=line.split('→',1); d[Path(a.strip()).name.casefold()]=b.strip()
    return d

def select_records(rows, *, include_all_audio=False, include_non_jukebox=False, include_research=False, track_keys=()):
    """Choose the requested output scope; scope names are separate from UI rows."""
    by_name={str(r['internal_name']).casefold():r for r in rows}
    if include_all_audio:
        allowed = rows
    elif include_research:
        allowed = [r for r in rows if r.get("research_candidate")]
    elif include_non_jukebox:
        allowed = [r for r in rows if int(r.get('internal_id', 0)) > 171
                   and r.get('jukebox_number') is None]
    else:
        # The official jukebox is exactly IDs 1..171. Apply this to explicit
        # selections too, so selecting the entire table cannot bypass scope.
        allowed = [r for r in rows if str(r.get('jukebox_number','')).isdigit()
                   and 1 <= int(r['jukebox_number']) <= 171]
    if track_keys:
        allowed_names = {str(r['internal_name']).casefold() for r in allowed}
        return [by_name[k.casefold()] for k in track_keys
                if k.casefold() in by_name and k.casefold() in allowed_names]
    if include_all_audio:
        return list(rows)
    if include_research:
        return allowed
    if include_non_jukebox:
        return allowed
    return allowed

def target_duration_repeats(total_frames, loop_start, sample_rate, target_minutes, max_additional=32):
    """Return nearest loop passes for intro + loop, expressed as extra plays."""
    loop_frames=total_frames-loop_start
    if sample_rate<=0 or loop_frames<=0 or target_minutes<=0:
        return None
    target_frames=target_minutes*60.0*sample_rate
    total_loop_plays=max(1,int(round((target_frames-loop_start)/loop_frames)))
    return max(0,min(max_additional,total_loop_plays-1))

def main():
    ap=argparse.ArgumentParser()
    for name in ('input','output','language','format','sample-rate','channels','bit-depth','bitrate','mp3-mode','flac-level','loop-repeats','loop-settings-path','fadeout','artist','album','genre','temp-session','artwork'):
        ap.add_argument('--'+name,required=name in ('input','output'),default='')
    ap.add_argument('--composer',default=None,help='Work-wide music credits; empty string omits the tag')
    ap.add_argument('--loop-minutes',type=float,default=0.0)
    ap.add_argument('--cancel-file')
    ap.add_argument('--loop-mode',choices=('track','common','target'),default='track')
    ap.add_argument('--jobs',type=int,default=2,help='Concurrent track conversions (1-8)')
    ap.add_argument('--include-candidates',action='store_true')
    ap.add_argument('--track',action='append',default=[]); ap.add_argument('--selection-file'); ap.add_argument('--include-unknown',action='store_true'); ap.add_argument('--include-non-jukebox',action='store_true'); ap.add_argument('--include-research',action='store_true'); ap.add_argument('--tags',action='store_true',default=True)
    a=ap.parse_args()
    if a.composer is None: a.composer=COMPOSER_EN if a.language=='en' else COMPOSER_JA
    if not a.temp_session: a.temp_session=uuid.uuid4().hex
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',a.temp_session):
        ap.error('invalid temporary session')
    if not math.isfinite(a.loop_minutes) or a.loop_minutes<0 or a.loop_minutes>240:
        ap.error('--loop-minutesは0〜240です')
    inp=Path(a.input); outdir=Path(a.output)
    if not inp.is_dir(): emit('ERROR',message=f'入力フォルダが見つかりません: {inp}'); return 2
    if not a.output.strip() or output_inside_input(inp,outdir):
        emit('ERROR',message='出力先は入力フォルダの外に指定してください'); return 2
    rows=load_inventory(APP_DIR)
    if a.selection_file:
        try:
            selection=json.loads(Path(a.selection_file).read_text(encoding='utf-8'))
            if not isinstance(selection,list) or not all(isinstance(k,str) for k in selection): raise ValueError('invalid selection')
            a.track.extend(selection)
        except (OSError,ValueError) as exc:
            emit('ERROR',message=str(exc)); return 2
    if a.include_unknown or a.include_non_jukebox or a.include_research:
        emit("ERROR",message="旧出力対象は使用できません"); return 2
    allowed=[r for r in rows if r.get("jukebox_number") or (a.include_candidates and r.get("research_candidate"))]
    selected=select_records(allowed,include_all_audio=True,track_keys=a.track)
    if a.track and not selected: emit('ERROR',message='選択したBCSTM名が現在の出力対象に含まれません'); return 2
    loop_settings={}
    try:
        raw_settings=json.loads(Path(a.loop_settings_path).read_text(encoding='utf-8'))
        loop_settings={str(k).casefold():v for k,v in raw_settings.items()}
    except Exception: pass
    files={p.name.casefold():p for p in inp.rglob('*.bcstm')}; outdir.mkdir(parents=True,exist_ok=True); converted=errors=skipped=0
    ff=APP_DIR/'tools'/'ffmpeg'/'bin'/'ffmpeg.exe'
    if not ff.is_file(): emit('ERROR',message='FFmpegが見つかりません'); return 2
    ff=str(ff)
    jobs=max(1,min(8,int(a.jobs or 2)))
    if not native_bcstm.NATIVE_AVAILABLE:
        emit('LOG', message='Native DSP core unavailable; using original Python decoder: '+str(native_bcstm.NATIVE_ERROR))
    else:
        emit('LOG', message='Native DSP core ABI 1 enabled')
    emit('LOG',message=f'並列変換: {jobs} worker(s)')
    planned=[]; output_owners={}
    for r in selected:
        fn=r['internal_filename']; src=files.get(fn.casefold())
        if not src: skipped+=1; continue
        key=str(r['internal_name']); title=resolve_title(r,a.language or 'jp',APP_DIR)
        ext={'WAV':'.wav','FLAC':'.flac','MP3':'.mp3','ALAC':'.m4a'}.get(a.format.upper(),'.wav')
        internal_id=r['internal_id']; track_no=r.get('jukebox_number')
        prefix=f"{int(track_no or internal_id):03d} " if isinstance(internal_id,int) else ''
        safe_title=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(title)).rstrip(' .') or key
        if safe_title.split('.',1)[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}:
            safe_title='_'+safe_title
        out=outdir/f"{prefix}{safe_title}{ext}"
        normalized_out=os.path.normcase(str(out.resolve())).casefold()
        if normalized_out in output_owners:
            errors+=1; emit('ERROR',internal_id=key,message=f'出力名が重複するため中止: {output_owners[normalized_out]} / {out.name}'); continue
        output_owners[normalized_out]=out.name
        if out.exists():
            skipped+=1; emit('LOG',message=f'スキップ(既存ファイル保護): {out.name}'); continue
        planned.append((r,src,out,key,title,ext,track_no))

    stage_dir=outdir/(".psmd-run_"+a.temp_session)
    stage_dir.mkdir(exist_ok=False)
    cancelled=threading.Event()
    watcher_done=threading.Event()
    if a.cancel_file:
        cancel_path=Path(a.cancel_file)
        def watch_cancel():
            while not watcher_done.is_set():
                if cancel_path.exists():
                    cancelled.set()
                    return
                watcher_done.wait(.03)
        threading.Thread(target=watch_cancel,daemon=True).start()
    cover_stage=None
    if a.artwork:
        cover_stage=stage_dir/("cover"+Path(a.artwork).suffix.lower())
        shutil.copyfile(a.artwork,cover_stage)
    def convert_one(task):
        r,src,out,key,title,ext,track_no=task
        digest=hashlib.sha1(key.encode('utf-8')).hexdigest()[:10]
        tempdir=APP_DIR/'temp'/f'run_{a.temp_session or "run"}'
        safe_out=stage_dir/f"tagstage_{digest}{ext}"
        wavtemp=tempdir/f'{digest}.wav'
        tempdir.mkdir(parents=True,exist_ok=True)
        messages=[f'変換開始: {src.name} → {out.name}']
        try:
            if cancelled.is_set(): raise InterruptedError("stopped by user")
            info=bcstm.parse_bcstm(src.read_bytes()); samples=native_bcstm.decode_to_samples(info,cancelled)
            if cancelled.is_set(): raise InterruptedError("stopped by user")
            frames=len(samples)//info['channels']; loopstart=info['loop_start'] if info['loop_flag'] else frames
            internal_id=r['internal_id']
            legacy_key=f"bgm{int(internal_id):04d}" if isinstance(internal_id,int) else key
            repeats_value=(int(a.loop_repeats or 0) if a.loop_mode=='common' else
                           loop_settings.get(key.casefold(),loop_settings.get(legacy_key,int(a.loop_repeats or 0))))
            repeats=max(0,min(32,int(repeats_value)))
            valid_loop=bool(info['loop_flag']) and 0<=loopstart<frames
            can_expand=valid_loop and not loop_expand.is_excluded(track_no)
            if a.loop_minutes>0:
                if can_expand:
                    loop_frames=frames-loopstart
                    repeats=target_duration_repeats(frames,loopstart,info['sample_rate'],a.loop_minutes) or 0
                    actual_frames=loopstart+(repeats+1)*loop_frames
                    messages.append(f'目標時間 {a.loop_minutes:g} 分: 追加{repeats}回を自動設定 (推定 {actual_frames/info["sample_rate"]:.2f} 秒)')
                else:
                    messages.append('ループ対象外' if loop_expand.is_excluded(track_no) else '目標時間: BCSTMループ情報がないため自動調整なし')
            expanded=False
            if repeats and can_expand:
                samples,stats=loop_expand.expand(samples,info['channels'],info['sample_rate'],loopstart,repeats=repeats+1,fade_seconds=float(a.fadeout or 0),mode='expand')
                expanded=True
                messages.append(f"ループ適用: {stats['out_frames']} frames / loop={stats['loop_frames']}")
                if track_no==115 and stats['fade_frames']:
                    messages.append(f"115:エンディング 特別フェードアウト: {stats['fade_frames']} frames")
            fade_seconds=float(a.fadeout or 0)
            if not valid_loop:
                # Genuine non-looping tracks always keep their natural ending.
                from edge_silence import trim_nonloop_edges
                samples,removed_lead,removed_tail=trim_nonloop_edges(
                    samples,info['channels'],info['sample_rate'])
                messages.append('非ループ曲: フェードアウトなし')
                if removed_lead or removed_tail:
                    messages.append(f'前後無音短縮: 先頭 {removed_lead} frames / 末尾 {removed_tail} frames')
            elif fade_seconds>0 and not expanded:
                if track_no==115 or can_expand:
                    samples,fade_frames=loop_expand.fade_out(samples,info['channels'],info['sample_rate'],fade_seconds)
                    if fade_frames: messages.append(f'フェードアウト適用: {fade_frames} frames')
            output_frames=len(samples)//info['channels']
            wavtemp.write_bytes(bcstm.samples_to_wav(samples,info['sample_rate'],info['channels']))
            settings={'sample_rate':None if a.sample_rate=='source' else int(a.sample_rate),'channels':None if a.channels=='source' else int(a.channels),'bit_depth':int(a.bit_depth or 16),'flac_level':int(a.flac_level or 5),'mp3_bitrate':int(a.bitrate or 320),'mp3_mode':'cbr' if a.mp3_mode.upper()=='CBR' else 'vbr2'}
            args=ffmpeg_tools.build_encode_args({'WAV':'WAV','FLAC':'FLAC','MP3':'MP3','ALAC':'Apple Lossless (ALAC)'}[a.format.upper()],settings)
            if a.format.upper()=='WAV' and args is None: shutil_copy(wavtemp,safe_out)
            else: ffmpeg_tools.convert_wav(ff,str(wavtemp),str(safe_out),args or [],cancelled)
            if cancelled.is_set(): raise InterruptedError("stopped by user")
            wavtemp.unlink(missing_ok=True)
            if a.tags:
                tags={"title":str(title),"artist":a.artist or ARTIST,
                      "album":a.album or ALBUM,"albumartist":a.artist or ARTIST,
                      "genre":a.genre or GENRE,"composer":a.composer,"year":"2015"}
                if track_no:
                    tags["track"]=f"{track_no}/171"
                cover_bytes=cover_stage.read_bytes() if cover_stage else None
                cover_mime="image/png" if cover_stage and cover_stage.suffix == ".png" else "image/jpeg"
                tag_backend.write_tags(safe_out,tags,cover_bytes,cover_mime,cancelled)
                if a.format.upper()=="WAV":
                    normalize_wav_info(safe_out,title,a.artist or ARTIST,a.album or ALBUM,a.genre or GENRE)
            if cancelled.is_set(): raise InterruptedError("stopped by user")
            if out.exists():
                safe_out.unlink(missing_ok=True)
                return ('skipped',key,[f'スキップ(変換中に既存ファイルを検出): {out.name}'])
            os.rename(safe_out,out)
            messages.append(f'完了: {out.name} ({output_frames} frames, {info["sample_rate"]} Hz, {info["channels"]} ch)')
            return ('converted',key,messages)
        except InterruptedError:
            return ('skipped',key,['停止済み'])
        except Exception as e:
            return ('error',key,messages+[f'{type(e).__name__}: {e}'])
        finally:
            safe_out.unlink(missing_ok=True)
            wavtemp.unlink(missing_ok=True)

    completed=0
    if jobs==1:
        results=(convert_one(task) for task in planned)
        for result in results:
            completed+=1; status,key,messages=result
            for message in messages: emit('LOG',message=message) if status!='error' else None
            if status=='error': emit('ERROR',internal_id=key,message=messages[-1]); errors+=1
            elif status=='converted': converted+=1
            else: skipped+=1
            emit('PROGRESS',current=completed,total=max(len(planned),1),internal_id=key,status=status)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs,thread_name_prefix='psmd-track') as pool:
            futures={pool.submit(convert_one,task):task[3] for task in planned}
            for future in concurrent.futures.as_completed(futures):
                completed+=1; key=futures[future]
                try: status,key,messages=future.result()
                except Exception as e: status,messages='error',[f'{type(e).__name__}: {e}']
                for message in messages: emit('LOG',message=message) if status!='error' else None
                if status=='error': emit('ERROR',internal_id=key,message=messages[-1]); errors+=1
                elif status=='converted': converted+=1
                else: skipped+=1
                emit('PROGRESS',current=completed,total=max(len(planned),1),internal_id=key,status=status)
    watcher_done.set()
    if cover_stage: cover_stage.unlink(missing_ok=True)
    try: stage_dir.rmdir()
    except OSError: pass
    try: (APP_DIR/'temp'/f'run_{a.temp_session}').rmdir()
    except OSError: pass
    emit('DONE',converted=converted,skipped=skipped,errors=errors); return 1 if errors else 0
def shutil_copy(src,dst):
    import shutil; shutil.copyfile(src,dst)
def normalize_wav_info(path,title,artist,album,genre):
    # Preserve UTF-8 RIFF INFO text if present; Mutagen also retains the ID3 tag.
    import struct, locale
    raw=bytearray(path.read_bytes())
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE': return
    # UTF-8 preserves all supported UI and custom metadata languages.
    enc='utf-8'
    texts={b'INAM':title,b'IART':artist,b'IPRD':album,b'IGNR':genre}; cursor=12; output=bytearray(raw[:12]); changed=False
    while cursor+8<=len(raw):
        key=bytes(raw[cursor:cursor+4]); size=struct.unpack_from('<I',raw,cursor+4)[0]; start=cursor+8; end=start+size
        if end>len(raw): return
        payload=bytes(raw[start:end])
        if key==b'LIST' and payload[:4]==b'INFO':
            sub=4; new=bytearray(b'INFO')
            while sub+8<=len(payload):
                sk=payload[sub:sub+4]; sz=struct.unpack_from('<I',payload,sub+4)[0]; st=sub+8; en=st+sz
                if en>len(payload): break
                val=payload[st:en]
                if sk in texts:
                    val=texts[sk].encode(enc,errors='replace')+b'\0'; changed=True
                new+=sk+struct.pack('<I',len(val))+val
                if len(val)&1:new+=b'\0'
                sub=en+(sz&1)
            payload=bytes(new)
        output+=key+struct.pack('<I',len(payload))+payload
        if len(payload)&1:output+=b'\0'
        cursor=end+(size&1)
    if changed:
        struct.pack_into('<I',output,4,len(output)-8); path.write_bytes(output)
if __name__=='__main__': raise SystemExit(main())
