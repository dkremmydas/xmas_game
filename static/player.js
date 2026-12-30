const $ = id => document.getElementById(id);
// Phones only allow sound after a tap. Reusing one element, first played by the
// Start tap, lets later stages speak by themselves.
const audio = new Audio();
let clip = 0;
let introStarted = false;

function browserVoice(text, spooky) {
  if (!text || !window.speechSynthesis) return;
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = 'el-GR';
  if (spooky) { speech.pitch = 0.1; speech.rate = 0.7; }
  speechSynthesis.speak(speech);
}

function play(url, text, spooky = false, blocked = () => {}) {
  const id = ++clip;
  window.speechSynthesis?.cancel();
  audio.src = url;
  audio.play().catch(error => {
    if (id !== clip) return;
    if (error.name === 'NotAllowedError') blocked();
    // Clip unavailable (e.g. no internet): use the phone's own voice.
    if (error.name === 'NotSupportedError') browserVoice(text, spooky);
  });
}

function speakStage() {
  play(`/audio/${state.stage}`, state.text);
}

function showPicture(n) {
  $('picture').style.backgroundImage = `url("/image/${n}"), radial-gradient(#2b3a67, #0b1020)`;
}

function showStage() {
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

function hasIntro() {
  return state.first && $('intro') && !$('start').hidden;
}

function readIntro() {
  introStarted = true;
  $('intro').hidden = false;
  $('begin').textContent = 'Ξεκινάμε!';
  play('/audio/0', $('intro').textContent, false, () => {
    // Browsers block sound until the first tap: ask for it, then show and read the text.
    introStarted = false;
    $('intro').hidden = true;
    $('begin').textContent = '🔊 Πατήστε εδώ';
  });
}

function showStart() {
  audio.pause();
  showPicture(0);
  $('stage').hidden = true;
  $('start').hidden = false;
  const underway = !state.first;
  $('begin').textContent = underway ? 'Συνέχεια' : 'Ξεκινάμε!';
  $('restart').hidden = !underway;
  introStarted = false;
  if (hasIntro()) readIntro();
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
  if (introStarted || !hasIntro()) showStage(); else readIntro();
};
document.addEventListener('click', () => {
  if (!introStarted && hasIntro()) readIntro(); // a tap anywhere works too
});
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
