const $ = id => document.getElementById(id);
// Phones only allow sound after a tap. Reusing one element, first played by the
// Start tap, lets later stages speak by themselves.
const audio = new Audio();
let clip = 0;
let introPlaying = false;

function browserVoice(text, spooky, done) {
  if (!text || !window.speechSynthesis) return done();
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = 'el-GR';
  speech.onend = speech.onerror = done;
  if (spooky) { speech.pitch = 0.1; speech.rate = 0.7; }
  speechSynthesis.speak(speech);
}

function play(url, text, spooky = false, next = () => {}) {
  const id = ++clip;
  const done = () => { if (id === clip) next(); }; // ignore clips that were interrupted
  audio.onended = done;
  window.speechSynthesis?.cancel();
  audio.src = url;
  audio.play().catch(error => {
    // Clip unavailable (e.g. no internet): use the phone's own voice.
    if (id === clip && error.name === 'NotSupportedError') browserVoice(text, spooky, done);
  });
}

function speakStage() {
  play(`/audio/${state.stage}`, state.text);
}

function showPicture(n) {
  $('picture').style.backgroundImage = `url("/image/${n}"), radial-gradient(#2b3a67, #0b1020)`;
}

function showStage() {
  introPlaying = false;
  $('start').hidden = true;
  $('stage').hidden = false;
  showPicture(state.stage);
  $('label').textContent = state.final ? 'Τέλος' : `Στάδιο ${state.stage}`;
  $('text').textContent = state.text;
  $('form').hidden = state.final;
  $('message').textContent = '';
  $('code').value = '';
  speakStage();
}

function showStart() {
  audio.pause();
  showPicture(0);
  $('stage').hidden = true;
  $('start').hidden = false;
  const underway = !state.first;
  $('begin').textContent = underway ? 'Συνέχεια' : 'Ξεκινάμε!';
  $('restart').hidden = !underway;
}

async function post(url, body = {}) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

$('begin').onclick = () => {
  // First tap reads the start page, then stage 1 opens by itself. A second tap skips ahead.
  if (!state.first || !$('intro') || introPlaying) return showStage();
  introPlaying = true;
  $('begin').textContent = 'Παράλειψη';
  play('/audio/0', $('intro').textContent, false, showStage);
};
$('listen').onclick = speakStage;
$('home').onclick = showStart;
$('restart').onclick = async () => {
  if (!confirm('Να ξεκινήσετε πάλι από την αρχή;')) return;
  state = await post('/restart');
  showStart();
};

$('form').onsubmit = async event => {
  event.preventDefault();
  $('send').disabled = true;
  try {
    const result = await post('/answer', { stage: state.stage, code: $('code').value });
    if (result.correct) {
      state = result.state;
      $('code').blur();
      showStage();
    } else {
      $('message').textContent = result.message;
      $('code').select();
      document.body.classList.remove('wrong');
      void document.body.offsetWidth; // restart the animation
      document.body.classList.add('wrong');
      play(result.audio, result.message, true);
    }
  } catch {
    $('message').textContent = 'Δεν υπάρχει σύνδεση με το παιχνίδι. Ελέγξτε το Wi-Fi και δοκιμάστε ξανά.';
  } finally {
    $('send').disabled = false;
  }
};
showStart();
