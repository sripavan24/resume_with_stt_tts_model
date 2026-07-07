/**
 * WebSocket client for the interview.
 * Manages the connection, audio streaming, and message handling.
 * Coordinates Recorder, Player, and the DOM.
 */

(function () {
  'use strict';

  const wsUrl = WS_URL;
  const questionEl = document.getElementById('questionText');
  const transcriptBox = document.getElementById('transcriptBox');
  const statusDot = document.getElementById('statusDot');
  const statusText = document.getElementById('statusText');
  const evaluationBox = document.getElementById('evaluationBox');
  const scoresContainer = document.getElementById('scoresContainer');
  const feedbackText = document.getElementById('feedbackText');
  const skipBtn = document.getElementById('skipBtn');
  const startBtn = document.getElementById('startBtn');
  const stopBtn = document.getElementById('stopBtn');
  const timerEl = document.getElementById('timer');
  const loadingOverlay = document.getElementById('loadingOverlay');

  const recorder = new AudioRecorder();
  const player = new AudioPlayer();

  let ws = null;
  let isRecording = false;
  let interviewEnded = false;
  let manualStop = false;
  let startTime = null;
  let timerInterval = null;

  // ---- Timer ----
  function startTimer() {
    startTime = Date.now();
    timerInterval = setInterval(() => {
      const elapsed = Math.floor((Date.now() - startTime) / 1000);
      const m = String(Math.floor(elapsed / 60)).padStart(2, '0');
      const s = String(elapsed % 60).padStart(2, '0');
      timerEl.textContent = `${m}:${s}`;
    }, 1000);
  }

  function stopTimer() {
    clearInterval(timerInterval);
  }

  // ---- Status ----
  function setStatus(state, text) {
    statusDot.className = 'status-dot ' + state;
    statusText.textContent = text;
  }

  // ---- Transcript ----
  function addTranscript(role, text) {
    const div = document.createElement('div');
    div.innerHTML = `<span class="${role}">${role === 'user' ? 'You' : 'AI'}:</span> ${escapeHtml(text)}`;
    transcriptBox.appendChild(div);
    transcriptBox.scrollTop = transcriptBox.scrollHeight;
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // ---- Scores ----
  function showEvaluation(scores, feedback, suggestions) {
    evaluationBox.classList.add('visible');
    scoresContainer.innerHTML = Object.entries(scores)
      .map(([k, v]) => {
        const cls = v >= 7 ? 'high' : v >= 4 ? 'medium' : 'low';
        return `<span class="score-badge ${cls}">${k}: ${v}</span>`;
      })
      .join('');
    feedbackText.innerHTML = `<strong>Feedback:</strong> ${feedback}<br>${suggestions ? `<strong>Suggestion:</strong> ${suggestions}` : ''}`;
  }

  // ---- Skip ----
  function enableSkip() {
    skipBtn.disabled = false;
  }

  function disableSkip() {
    skipBtn.disabled = true;
  }

  skipBtn.addEventListener('click', () => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'skip_question' }));
      disableSkip();
    }
  });

  // ---- Start / Stop button state ----
  function setControlsConnected() {
    startBtn.disabled = true;
    stopBtn.disabled = false;
  }

  function setControlsDisconnected() {
    startBtn.disabled = false;
    stopBtn.disabled = true;
    disableSkip();
  }

  startBtn.addEventListener('click', () => {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return; // already connecting/connected
    }
    interviewEnded = false;
    manualStop = false;
    setControlsConnected();
    connect();
  });

  stopBtn.addEventListener('click', () => {
    manualStop = true;
    isRecording = false;
    recorder.stop();
    stopTimer();
    disableSkip();
    stopBtn.disabled = true;

    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      // Show the loading overlay only if the interview had actually started
      // (question_index > 0 server-side), since the backend generates a
      // final report on disconnect once at least one question was answered.
      setStatus('processing', 'Ending interview...');
      loadingOverlay.classList.add('visible');
      ws.close(1000, 'user_stopped');
    } else {
      // Nothing was connected — just reset the UI.
      setControlsDisconnected();
      setStatus('processing', 'Not connected');
    }
  });

  // ---- WebSocket Connection ----
  function connect() {
    ws = new WebSocket(wsUrl);
    setStatus('processing', 'Connecting...');

    ws.onopen = () => {
      setStatus('listening', 'Connected. Waiting for first question...');
      startTimer();
      ws.send(JSON.stringify({ type: 'start_stream' }));
      isRecording = true;
      recorder.start((chunk) => {
        if (ws && ws.readyState === WebSocket.OPEN && isRecording && !interviewEnded) {
          ws.send(chunk);
        }
      }).catch((err) => {
        console.error('Recorder init failed:', err);
        setStatus('processing', 'Microphone access denied');
      });
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleMessage(msg);
      } catch (e) {
        // binary audio chunk received (shouldn't happen if we use JSON only)
      }
    };

    ws.onclose = (event) => {
      isRecording = false;
      recorder.stop();

      if (interviewEnded) {
        // Final report already handled in handleFinalReport(); just reset controls.
        setControlsDisconnected();
        return;
      }

      if (manualStop) {
        // User pressed Stop before a final report arrived (e.g. stopped
        // before the first question was even answered). Reset the UI
        // instead of trying to reconnect.
        stopTimer();
        loadingOverlay.classList.remove('visible');
        setStatus('processing', 'Interview stopped');
        setControlsDisconnected();
        return;
      }

      // Unexpected drop — try to reconnect.
      setStatus('processing', 'Disconnected. Reconnecting...');
      setTimeout(connect, 3000);
    };

    ws.onerror = (err) => {
      console.error('WebSocket error:', err);
    };
  }

  // ---- Message Handler ----
  function handleMessage(msg) {
    switch (msg.type) {
      case 'question':
        handleQuestion(msg);
        break;
      case 'transcript':
        handleTranscript(msg);
        break;
      case 'evaluation':
        handleEvaluation(msg);
        break;
      case 'ready_for_next':
        setStatus('listening', 'Listening...');
        enableSkip();
        break;
      case 'interview_ending':
        setStatus('processing', 'Interview ending...');
        disableSkip();
        loadingOverlay.classList.add('visible');
        break;
      case 'final_report':
        handleFinalReport(msg);
        break;
      case 'stream_started':
        setStatus('listening', 'Stream started');
        break;
      case 'stream_stopped':
        setStatus('processing', 'Stream stopped');
        break;
      case 'question_skipped':
        setStatus('listening', 'Question skipped');
        break;
      default:
        console.log('Unknown message type:', msg.type);
    }
  }

  function handleQuestion(msg) {
    questionEl.textContent = msg.question || '...';
    questionEl.classList.remove('thinking');
    if (msg.audio) {
      setStatus('speaking', 'AI is speaking...');
      disableSkip();
      player.playPCM16(msg.audio, msg.sample_rate || 16000).then(() => {
        setStatus('listening', 'Listening...');
        enableSkip();
      });
    } else {
      setStatus('listening', 'Listening...');
      enableSkip();
    }
    addTranscript('ai', msg.question);
    evaluationBox.classList.remove('visible');
  }

  function handleTranscript(msg) {
    addTranscript('user', msg.text);
  }

  function handleEvaluation(msg) {
    showEvaluation(msg.scores, msg.feedback, msg.suggestions);
  }

  function handleFinalReport(msg) {
    interviewEnded = true;
    isRecording = false;
    recorder.stop();
    stopTimer();
    loadingOverlay.classList.add('visible');
    setControlsDisconnected();

    if (msg.redirect_url) {
      setTimeout(() => {
        window.location.href = msg.redirect_url;
      }, 2000);
    }
  }

  // ---- Initialize ----
  // Connection no longer starts automatically — the user must click
  // "Start Interview". See startBtn click handler above.
  setControlsDisconnected();
})();