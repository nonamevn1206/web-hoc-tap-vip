/* Audio stays in IndexedDB on the recording device. Only references enter attempt history. */
(() => {
  'use strict';
  let connection;
  function database() {
    if (!connection) connection = new Promise((resolve, reject) => {
      const request = indexedDB.open('zopalish-speaking', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('responses');
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => { connection = null; reject(request.error); };
    });
    return connection;
  }

  async function stored(key, value) {
    const db = await database();
    return new Promise((resolve, reject) => {
      const tx = db.transaction('responses', value ? 'readwrite' : 'readonly');
      const store = tx.objectStore('responses');
      const op = value ? store.put(value, key) : store.get(key);
      tx.oncomplete = () => resolve(op.result);
      tx.onabort = () => reject(tx.error || Error('Không thể lưu bản ghi.'));
    });
  }

  function element(tag, text) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  }

  function mount({left, right, exam, scope, elapsedStart, onComplete}) {
    const questions = exam.questions;
    const prefix = scope + ':' + exam.id + ':' + elapsedStart + ':';
    const refs = {};
    let index = 0, stream, recorder, prompt, nextTimer, tick, stopped = false, busy = false;
    let generation = 0, flush = Promise.resolve(), phase = 'idle', phaseRead = -1;
    const urls = [];
    const heading = element('h3'), instructions = element('p'), extraStimulus = element('div'), information = element('pre'), photos = element('div');
    information.style.whiteSpace = 'pre-wrap';
    const status = element('p'), start = element('button', 'Bắt đầu ghi âm'), finish = element('button');
    const vuWrap = document.createElement('div');
    vuWrap.className = 'w-full h-2.5 rounded-full bg-[var(--bg-subtle)] border border-[var(--border-glass)] overflow-hidden my-1';
    const vuFill = document.createElement('div');
    vuFill.className = 'h-full w-0 bg-emerald-500 transition-all duration-75';
    vuWrap.append(vuFill);
    let vuCtx = null, vuRaf = null;
    const stopVu = () => {
      if (vuRaf) { cancelAnimationFrame(vuRaf); vuRaf = null; }
      if (vuCtx) { try { vuCtx.close(); } catch (_) {} vuCtx = null; }
      vuFill.style.width = '0%';
    };
    const startVu = (srcStream) => {
      stopVu();
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC || !srcStream) return;
        vuCtx = new AC();
        const analyser = vuCtx.createAnalyser();
        analyser.fftSize = 64;
        vuCtx.createMediaStreamSource(srcStream).connect(analyser);
        const buf = new Uint8Array(analyser.frequencyBinCount);
        const tickVu = () => {
          if (!stream || stopped) return stopVu();
          analyser.getByteFrequencyData(buf);
          const avg = buf.reduce((a, b) => a + b, 0) / Math.max(1, buf.length);
          const pct = Math.min(100, Math.round((avg / 96) * 100));
          vuFill.style.width = `${pct}%`;
          vuRaf = requestAnimationFrame(tickVu);
        };
        tickVu();
      } catch (_) {}
    };
    const review = element('div');
    start.className = finish.className = 'pill-tab';
    status.setAttribute('role','status');
    finish.hidden = true;
    left.replaceChildren(heading, instructions, extraStimulus, information, photos);
    right.replaceChildren(element('p','Câu hỏi dùng giọng tổng hợp · Mạch thi chuẩn Prep → Ghi âm → Nghe lại (lưu cục bộ).'), status, vuWrap, start, finish, review);
    const release = () => {
      stopVu();
      stream?.getTracks().forEach(track => track.stop());
      stream = null;
    };
    const clearTimer = () => { clearTimeout(nextTimer); clearInterval(tick); };
    const show = () => {
      const q = questions[index];
      if (!q) return;
      const partLabel = q.task_type ? ('Task ' + q.number + ' · ' + q.task_type) : ('Part ' + q.number);
      heading.textContent = q.display_number ? ('Part ' + q.number + ' · ' + q.display_number) : (partLabel + ' · ' + (index + 1) + '/' + questions.length);
      information.textContent = q.information || '';
      information.hidden = !q.information;
      instructions.textContent = q.question;
      extraStimulus.replaceChildren();
      if (q.simulation_note) {
        const note = element('p', q.simulation_note);
        note.className = 'text-xs p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-800 dark:text-amber-200 my-2';
        extraStimulus.append(note);
      }
      if (q.passage) {
        const box = element('blockquote', q.passage);
        box.className = 'p-3 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-glass)] text-sm leading-relaxed my-2';
        extraStimulus.append(box);
      }
      if (q.schedule_html) {
        const wrap = document.createElement('div');
        wrap.className = 'overflow-x-auto my-2';
        wrap.innerHTML = q.schedule_html;
        extraStimulus.append(wrap);
      }
      photos.replaceChildren(...(q.photos || []).map((p, i) => {
        const fig = element('figure'), img = element('img');
        img.src = p.url; img.alt = 'Ảnh ' + (i + 1); img.style.maxWidth = '100%';
        const link = element('a',p.credit + ' · ' + p.license);
        link.href = p.source; link.target = '_blank'; link.rel = 'noopener';
        const caption = element('figcaption'); caption.append(link); fig.append(img,caption); return fig;
      }));
    };
    function fail(error) {
      if (stopped) return;
      clearTimer(); release(); busy = false; start.disabled = false; finish.hidden = true;
      status.textContent = 'Chưa thể tiếp tục. ' + error.message;
    }
    function playback(i, blob) {
      const audio = element('audio'), url = URL.createObjectURL(blob);
      urls.push(url); audio.src = url; audio.controls = true;
      audio.dataset.response = questions[i].id;
      const label = element('p','Câu trả lời ' + (i + 1));
      review.append(label,audio);
    }
    function countdown(seconds, label, done) {
      clearTimer();
      const until = Date.now() + seconds * 1000;
      const update = () => { status.textContent = label + ' · ' + Math.max(0,Math.ceil((until-Date.now())/1000)) + ' s'; };
      update(); tick = setInterval(update,200);
      nextTimer = setTimeout(() => { clearTimer(); done(); }, seconds * 1000);
    }
    function beginRecording() {
      if (stopped) return;
      clearTimer();
      const q = questions[index], chunks = [], i = index;
      try { recorder = new MediaRecorder(stream); } catch (error) { fail(error); return; }
      const current = recorder;
      current.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      let resolveFlush;
      flush = new Promise(resolve => { resolveFlush = resolve; });
      current.onstop = async () => {
        clearTimer();
        try {
          const blob = new Blob(chunks, {type:current.mimeType});
          if (!blob.size) throw Error('Không nhận được dữ liệu micro.');
          const key = prefix + q.id;
          await stored(key,blob);
          refs[q.id] = key;
          if (right.isConnected) playback(i,blob);
          index++;
          if (!stopped) await next();
        } catch (error) { fail(error); } finally { resolveFlush(); }
      };
      current.onerror = event => fail(event.error || Error('Lỗi thu âm.'));
      try { current.start(250); } catch (error) { resolveFlush(); fail(error); return; }
      phase = 'record'; finish.textContent = 'Lưu và chuyển câu'; finish.hidden = !exam.untimed;
      countdown(q.response_seconds,'Đang ghi',() => { if (current.state === 'recording') current.stop(); });
    }
    async function next() {
      if (stopped) return;
      if (index === questions.length) {
        release(); start.hidden = finish.hidden = true;
        status.textContent = 'Đã lưu ' + index + ' bản ghi.';
        if (busy) onComplete();
        return;
      }
      show(); phase = 'prompt'; finish.hidden = true;
      if (questions[index].reading_seconds && phaseRead !== index) {
        phaseRead = index;
        instructions.hidden = true;
        countdown(questions[index].reading_seconds, 'Đọc thông tin', () => { instructions.hidden = false; next(); });
        return;
      }
      instructions.hidden = false;
      const startPrepOrRecord = () => {
        const seconds = questions[index].prep_seconds;
        if (!seconds) { beginRecording(); return; }
        phase = 'prepare'; finish.textContent = 'Bắt đầu trả lời'; finish.hidden = !exam.untimed;
        countdown(seconds,'Chuẩn bị',beginRecording);
      };
      if (!questions[index].audio) {
        startPrepOrRecord();
        return;
      }
      prompt = new Audio(questions[index].audio);
      const current = prompt;
      status.textContent = 'Đang phát câu hỏi';
      current.onerror = () => fail(Error('Không phát được câu hỏi.'));
      current.onended = () => {
        if (stopped || current !== prompt) return;
        startPrepOrRecord();
      };
      try { await current.play(); } catch (error) { fail(error); }
    }
    finish.onclick = () => {
      if (!exam.untimed) return;
      if (phase === 'prepare') beginRecording();
      else if (recorder?.state === 'recording') recorder.stop();
    };
    start.disabled = true;
    start.onclick = async () => {
      if (busy || stopped) return;
      start.disabled = true; busy = true; const attempt = generation;
      try {
        const acquired = await navigator.mediaDevices.getUserMedia({audio:true});
        if (stopped || attempt !== generation) { acquired.getTracks().forEach(track=>track.stop()); return; }
        stream = acquired;
        startVu(stream);
        await next();
      } catch (error) { fail(error); }
    };
    const ready = (async () => {
      for (let i=0; i<questions.length; i++) {
        const key = prefix + questions[i].id;
        const blob = await stored(key);
        if (stopped) return;
        if (!blob?.size) break;
        refs[questions[i].id] = key; playback(i,blob); index++;
      }
      if (index === questions.length) await next();
      else { show(); start.disabled = false; start.textContent = index ? 'Tiếp tục ghi âm' : 'Bắt đầu ghi âm'; }
    })();
    ready.catch(fail);
    async function stop() {
      stopped = true; generation++; clearTimer(); prompt?.pause();
      if (recorder?.state === 'recording') recorder.stop();
      release(); await ready; await flush;
      finish.hidden = start.hidden = true;
      return {...refs};
    }
    return {stop, dispose() { stop().catch(()=>{}); urls.forEach(url=>URL.revokeObjectURL(url)); }};
  }
  window.AptisSpeaking = {mount};
})();
