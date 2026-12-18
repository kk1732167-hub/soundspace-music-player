const audio = document.querySelector("#audio-player");
const cards = [...document.querySelectorAll(".track-card")];
const playButton = document.querySelector("#play-button");
const progress = document.querySelector("#progress");
let currentIndex = -1;
let currentTrackId = null;
let countedCurrentTrack = false;
let shuffled = false;
let repeat = false;
let activeFilter = "all";
let searchTerm = "";

function formatTime(seconds) {
  if (!Number.isFinite(seconds)) return "0:00";
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}

function loadTrack(index, autoplay = true) {
  if (!cards.length) return;
  currentIndex = (index + cards.length) % cards.length;
  const card = cards[currentIndex];
  currentTrackId = card.dataset.id;
  countedCurrentTrack = false;
  const source = card.dataset.audio;
  document.querySelector("#player-title").textContent = card.querySelector("strong").textContent;
  document.querySelector("#player-artist").textContent = card.querySelector(".track-play span:last-child").textContent;
  const cover = document.querySelector("#player-cover");
  if (card.dataset.cover) {
    cover.textContent = "";
    cover.style.background = `center / cover no-repeat url("${card.dataset.cover}")`;
  } else {
    cover.textContent = "♫";
    cover.style.background = "linear-gradient(140deg,#27583d,#703355)";
  }
  if (!source) {
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    playButton.textContent = "▶";
    playButton.setAttribute("aria-label", "Audio file not available");
    return;
  }
  audio.src = source;
  if (autoplay) audio.play().catch(() => {});
}

cards.forEach((card, index) => {
  card.querySelector(".track-play").addEventListener("click", () => loadTrack(index));
});
playButton.addEventListener("click", () => {
  if (!audio.src && cards.length) {
    const firstVisible = cards.findIndex(card => !card.hidden);
    return loadTrack(firstVisible < 0 ? 0 : firstVisible);
  }
  if (audio.paused) audio.play().catch(() => {});
  else audio.pause();
});
audio.addEventListener("play", () => {
  playButton.textContent = "Ⅱ";
  playButton.setAttribute("aria-label", "Pause");
  if (currentTrackId && !countedCurrentTrack) {
    const card = cards.find(item => item.dataset.id === currentTrackId);
    if (card) fetch(card.dataset.playUrl, { method: "POST" }).catch(() => {});
    countedCurrentTrack = true;
  }
});
audio.addEventListener("pause", () => { playButton.textContent = "▶"; playButton.setAttribute("aria-label", "Play"); });
audio.addEventListener("loadedmetadata", () => { document.querySelector("#duration").textContent = formatTime(audio.duration); });
audio.addEventListener("timeupdate", () => {
  document.querySelector("#current-time").textContent = formatTime(audio.currentTime);
  progress.value = audio.duration ? (audio.currentTime / audio.duration) * 100 : 0;
});
audio.addEventListener("ended", () => {
  if (repeat) { audio.currentTime = 0; countedCurrentTrack = true; audio.play(); }
  else nextTrack();
});
progress.addEventListener("input", () => { if (audio.duration) audio.currentTime = (progress.value / 100) * audio.duration; });
document.querySelector("#volume").addEventListener("input", event => { audio.volume = Number(event.target.value); });
function stepTrack(direction) {
  const available = cards.map((card, index) => card.hidden ? -1 : index).filter(index => index >= 0);
  if (!available.length) return;
  if (shuffled && direction > 0) return loadTrack(available[Math.floor(Math.random() * available.length)]);
  let position = available.indexOf(currentIndex);
  if (position < 0) position = direction > 0 ? -1 : 0;
  loadTrack(available[(position + direction + available.length) % available.length]);
}
function nextTrack() { stepTrack(1); }
document.querySelector("#next-button").addEventListener("click", nextTrack);
document.querySelector("#previous-button").addEventListener("click", () => stepTrack(-1));
document.querySelector("#back-10-button").addEventListener("click", () => {
  if (audio.src) audio.currentTime = Math.max(0, audio.currentTime - 10);
});
document.querySelector("#forward-10-button").addEventListener("click", () => {
  if (audio.src && Number.isFinite(audio.duration)) {
    audio.currentTime = Math.min(audio.duration, audio.currentTime + 10);
  }
});
document.querySelector("#shuffle-button").addEventListener("click", event => {
  shuffled = !shuffled;
  event.currentTarget.classList.toggle("active", shuffled);
  event.currentTarget.setAttribute("aria-pressed", String(shuffled));
  event.currentTarget.title = shuffled ? "Shuffle on" : "Shuffle off";
});
document.querySelector("#repeat-button").addEventListener("click", event => {
  repeat = !repeat;
  event.currentTarget.classList.toggle("active", repeat);
  event.currentTarget.setAttribute("aria-pressed", String(repeat));
  event.currentTarget.title = repeat ? "Repeat on" : "Repeat off";
});

function updateVisibleTracks() {
  let visible = 0;
  cards.forEach(card => {
    const textMatch = `${card.dataset.title} ${card.dataset.artist}`.includes(searchTerm);
    const categoryMatch = activeFilter === "all" || (activeFilter === "favorites" ? card.dataset.favorite === "true" : card.dataset.category === activeFilter);
    card.hidden = !(textMatch && categoryMatch);
    if (!card.hidden) visible += 1;
  });
  document.querySelector("#track-count").textContent = `${visible} track${visible === 1 ? "" : "s"}`;
}

document.querySelector("#search-input").addEventListener("input", event => {
  searchTerm = event.target.value.trim().toLowerCase();
  updateVisibleTracks();
});
document.querySelectorAll(".filter").forEach(button => button.addEventListener("click", () => {
  activeFilter = button.dataset.filter;
  document.querySelectorAll(".filter").forEach(item => item.classList.toggle("active", item === button));
  updateVisibleTracks();
}));
