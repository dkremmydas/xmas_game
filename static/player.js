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
  speech.onstart = () => setSpeaking(true);
  speech.onend = speech.onerror = () => setSpeaking(false);
  if (spooky) { speech.pitch = 0.1; speech.rate = 0.7; }
  speechSynthesis.speak(speech);
}

function play(url, text, spooky = false, blocked = () => {}) {
  const id = ++clip;
  window.speechSynthesis?.cancel();
  // A new address each time, so an old recording is never replayed.
  audio.src = loaded[url] || `${url}${url.includes('?') ? '&' : '?'}t=${Date.now()}`;
  audio.play().catch(error => {
    if (id !== clip) return;
    if (error.name === 'NotAllowedError') blocked();
    // Clip unavailable (e.g. no internet): use the phone's own voice.
    if (error.name === 'NotSupportedError') browserVoice(text, spooky);
  });
}

function speakStage() {
  play(state.audio, state.text);
}

// Once this voice is loaded, fetch the next one, so it starts at once when the code is found.
const loaded = {};
async function loadNextVoice() {
  const next = $('start').hidden ? state.next_audio : state.audio;
  if (!next || next in loaded) return;
  loaded[next] = null; // on its way
  try {
    const response = await fetch(next);
    if (!response.ok) throw new Error(response.status);
    loaded[next] = URL.createObjectURL(await response.blob());
  } catch {
    delete loaded[next]; // it will be streamed instead
  }
}
audio.addEventListener('canplaythrough', loadNextVoice);

// The picture fills the screen. The part that does not fit is shown by gliding over it,
// from the middle to one side, to the other and back, while a voice is speaking.
const stillPicture = matchMedia('(prefers-reduced-motion: reduce)').matches;
let glide = null;
let speaking = false;

function setSpeaking(value) {
  speaking = value;
  if (speaking && !stillPicture) glide?.play(); else glide?.pause();
}

function fitPicture() {
  const photo = $('photo');
  if (!photo.naturalWidth) return;
  const progress = glide?.effect.getComputedTiming().progress ?? 0;
  glide?.cancel();
  const scale = Math.max(innerWidth / photo.naturalWidth, innerHeight / photo.naturalHeight);
  const width = photo.naturalWidth * scale, height = photo.naturalHeight * scale;
  photo.style.width = `${width}px`;
  photo.style.height = `${height}px`;
  const extraX = width - innerWidth, extraY = height - innerHeight;
  const at = part => ({ transform: `translate(${-extraX * part}px, ${-extraY * part}px)`, easing: 'ease-in-out' });
  const duration = Math.max(16000, (extraX + extraY) * 2 / 35 * 1000); // about 35 pixels a second
  glide = photo.animate([at(0.5), at(0), at(0.5), at(1), at(0.5)], { duration, iterations: Infinity });
  glide.currentTime = progress * duration;
  setSpeaking(speaking);
}

function showPicture(n) {
  const photo = $('photo');
  if (photo.dataset.page === String(n)) return;
  photo.dataset.page = n;
  photo.hidden = true; // until loaded; a page without a picture keeps the plain background
  glide?.cancel();
  glide = null;
  photo.src = `/image/${n}`;
}

// Once this picture is done, fetch the next one, so it is ready when the code is found.
const nextPicture = new Image();
function loadNextPicture() {
  const next = $('photo').dataset.page === '0' ? state.stage : state.next;
  if (next) nextPicture.src = `/image/${next}`;
}

$('photo').onload = () => { $('photo').hidden = false; fitPicture(); loadNextPicture(); };
$('photo').onerror = loadNextPicture;
window.addEventListener('resize', fitPicture);
audio.addEventListener('playing', () => setSpeaking(true));
for (const event of ['pause', 'ended', 'emptied']) audio.addEventListener(event, () => setSpeaking(false));

function hideTexts() {
  for (const story of document.querySelectorAll('.story')) story.hidden = true;
}

function showStage() {
  $('start').hidden = true;
  $('stage').hidden = false;
  showPicture(state.stage);
  $('label').textContent = state.final ? 'Τέλος' : `Στάδιο ${state.stage}`;
  $('text').textContent = state.text;
  hideTexts();
  $('form').hidden = state.final;
  $('previous').hidden = !state.previous;
  $('message').textContent = '';
  $('code').value = '';
  speakStage();
}

function hasIntro() {
  return state.first && $('intro') && !$('start').hidden;
}

function readIntro() {
  introStarted = true;
  $('begin').textContent = 'Ξεκινάμε!';
  play('/audio/0', $('intro').textContent, false, () => {
    // Browsers block sound until the first tap: ask for it, then read the text.
    introStarted = false;
    $('begin').textContent = '🔊 Πατήστε εδώ';
  });
}

function showStart() {
  audio.pause();
  showPicture(0);
  hideTexts();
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
$('previous').onclick = async () => {
  state = await post('/back');
  showStage();
};
for (const button of document.querySelectorAll('[data-shows]')) {
  button.onclick = () => { $(button.dataset.shows).hidden = !$(button.dataset.shows).hidden; };
}
$('restart').onclick = $('reset').onclick = async () => {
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
