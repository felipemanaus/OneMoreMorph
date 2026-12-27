(() => {
  'use strict';

  const $ = id => document.getElementById(id);
  const audio = $('audio');
  const pair = $('pair');
  const rates = [...document.querySelectorAll('input[name=rate]')];
  const seek = $('seek');
  const stage = createStage();
  window.OneMoreMorphStage = stage;

  const pairs = {
    'end-of-line-to-derezzed': ['End of Line', 'Derezzed'],
    'high-life-to-voyager': ['High Life', 'Voyager'],
  };
  for (const [folder, titles] of Object.entries(pairs)) {
    pair.add(new Option(titles.join(' → '), folder));
  }

  // generate_transition.py concatenates A, six checkpoints and B, each four seconds long.
  // Neither the two endpoint loops nor the synth tail advance the morph.
  const loopSeconds = 4;
  const morphSeconds = 6 * loopSeconds;

  function clock(seconds) {
    return Math.floor(seconds / 60) + ':' + String(Math.floor(seconds % 60)).padStart(2, '0');
  }

  function button(id, active, label) {
    const control = $(id);
    control.classList.toggle('active', active);
    control.title = label;
    control.setAttribute('aria-label', label);
  }

  function updatePosition() {
    const time = audio.currentTime;
    const playing = !audio.paused && !audio.ended && !audio.seeking && !audio.error
      && audio.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA;
    stage.setState({ playing, progress: (time - loopSeconds) / morphSeconds });
    const elapsed = clock(time);
    if ($('elapsed').textContent !== elapsed) {
      $('elapsed').textContent = elapsed;
      seek.setAttribute('aria-valuetext', elapsed);
    }
    if (!seek.disabled) {
      seek.value = time;
      seek.style.setProperty('--fill', (100 * time / audio.duration) + '%');
    }
  }

  function sync() {
    const ready = Number.isFinite(audio.duration) && audio.duration > 0 && !audio.error;
    seek.disabled = !ready;
    seek.max = ready ? audio.duration : 0;
    $('duration').textContent = ready ? clock(audio.duration) : '–:––';
    if (!ready) {
      seek.value = 0;
      seek.style.setProperty('--fill', '0%');
    }
    const active = !audio.paused && !audio.ended && !audio.error;
    button('play', active, active ? 'Pause' : 'Play');
    updatePosition();
  }

  function showError() {
    $('error').textContent = 'Unable to play this WAV. Check the file or select another transition.';
    sync();
  }

  async function play() {
    $('error').textContent = '';
    try {
      await audio.play();
    } catch (error) {
      // A pause or a change of source can interrupt a pending play request.
      if (error.name !== 'AbortError') showError();
    }
  }

  function selectTransition() {
    const resume = !audio.paused && !audio.ended && !audio.error;
    const folder = pair.value;
    const rate = rates.find(input => input.checked).value;
    const [titleA, titleB] = pairs[folder];
    $('error').textContent = '';
    audio.pause();
    audio.src = 'transitions/' + folder + '/mutation-' + rate + '/transition.wav';
    audio.load();
    stage.setState({
      trackA: { title: titleA, artist: 'Daft Punk' },
      trackB: { title: titleB, artist: 'Daft Punk' },
      levelA: null, levelB: null,
    });
    sync();
    if (resume) play();
  }

  function skip(direction) {
    const count = pair.length * rates.length;
    const current = pair.selectedIndex * rates.length + rates.findIndex(input => input.checked);
    const next = (current + direction + count) % count;
    pair.selectedIndex = Math.floor(next / rates.length);
    rates[next % rates.length].checked = true;
    selectTransition();
  }

  pair.addEventListener('change', selectTransition);
  for (const rate of rates) rate.addEventListener('change', selectTransition);
  $('previous').addEventListener('click', () => skip(-1));
  $('next').addEventListener('click', () => skip(1));
  $('play').addEventListener('click', () => {
    if (!audio.paused) return audio.pause();
    if (audio.error) audio.load();
    play();
  });
  seek.addEventListener('input', () => {
    audio.currentTime = seek.valueAsNumber;
    updatePosition();
  });
  for (const event of ['durationchange', 'play', 'playing', 'pause', 'waiting', 'seeking', 'seeked', 'ended']) {
    audio.addEventListener(event, sync);
  }
  audio.addEventListener('error', showError);

  $('volume').addEventListener('input', () => {
    audio.muted = false;
    audio.volume = $('volume').valueAsNumber;
  });
  $('mute').addEventListener('click', () => {
    if (!audio.volume) {
      audio.volume = 1;
      audio.muted = false;
    } else {
      audio.muted = !audio.muted;
    }
  });
  audio.addEventListener('volumechange', () => {
    const volume = audio.muted ? 0 : audio.volume;
    $('volume').value = volume;
    $('volume').style.setProperty('--fill', volume * 100 + '%');
    button('mute', !volume, volume ? 'Mute' : 'Unmute');
  });

  $('expand').hidden = !document.fullscreenEnabled;
  $('expand').addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen();
  });
  document.addEventListener('fullscreenchange', () => {
    const full = !!document.fullscreenElement;
    button('expand', full, full ? 'Exit fullscreen' : 'Fullscreen');
  });

  // Only the artwork uses animation time. Playback always follows the audio element.
  const frameMs = 1000 / 24;
  let frame, lastDraw = 0;
  function tick(now) {
    const delta = now - lastDraw;
    if (delta >= frameMs) {
      lastDraw = now - delta % frameMs;
      if (!audio.paused) updatePosition();
      stage.draw(now / 1000);
    }
    frame = requestAnimationFrame(tick);
  }
  function start() {
    cancelAnimationFrame(frame);
    sync();
    frame = requestAnimationFrame(tick);
  }
  window.addEventListener('pagehide', () => cancelAnimationFrame(frame));
  window.addEventListener('pageshow', event => {
    if (event.persisted) start();
  });
  selectTransition();
  start();
})();
