const $ = (id) => document.getElementById(id);
const form = $("form"), drop = $("drop"), audioInput = $("audio"), player = $("player");
let settings = { max_upload_mb: 200 };
let result = null;

fetch("/api/config").then((reply) => reply.json()).then((loaded) => { settings = loaded; });

function setStatus(message, isError = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", isError);
}

function showFile() {
  const file = audioInput.files[0];
  $("file-name").textContent = file ? file.name : "Choose audio";
  $("file-note").textContent = file ? `${(file.size / 1048576).toFixed(1)} MB` : "or drop it here";
}

audioInput.addEventListener("change", showFile);
for (const type of ["dragenter", "dragover"]) {
  drop.addEventListener(type, (event) => { event.preventDefault(); drop.classList.add("over"); });
}
for (const type of ["dragleave", "drop"]) {
  drop.addEventListener(type, (event) => { event.preventDefault(); drop.classList.remove("over"); });
}
drop.addEventListener("drop", (event) => {
  if (!event.dataTransfer.files.length) return;
  audioInput.files = event.dataTransfer.files;
  showFile();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = audioInput.files[0];
  if (file.size > settings.max_upload_mb * 1048576) {
    return setStatus(`The file is larger than ${settings.max_upload_mb} MB.`, true);
  }
  const body = new FormData(form);
  body.append("audio", file);
  const began = Date.now();
  const tick = () => setStatus(`Matching words to the audio… ${Math.round((Date.now() - began) / 1000)} s`);
  tick();
  const timer = setInterval(tick, 1000);
  $("submit").disabled = true;
  try {
    const reply = await fetch("/api/align", { method: "POST", body });
    const data = await reply.json().catch(() => ({}));
    if (!reply.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Check the server window.");
    showResult(data, file);
    setStatus("");
  } catch (error) {
    setStatus(error instanceof TypeError ? "The server is not reachable. Start Word Stamp again." : error.message, true);
  } finally {
    clearInterval(timer);
    $("submit").disabled = false;
  }
});

function showResult(data, file) {
  result = data;
  $("total").textContent = data.total_words;
  $("duration").textContent = data.duration;
  showJson(JSON.stringify(data, null, 2));
  $("seek").max = data.duration;
  if (player.src) URL.revokeObjectURL(player.src);
  player.src = URL.createObjectURL(file);
  showPosition();
  $("result").hidden = false;
  $("result").scrollIntoView({ block: "start" });
}

function showJson(json) {
  // Colour the keys. The text itself is unchanged, so copy and download can read it back.
  $("json").replaceChildren(...json.split(/("\w+")(?=: )/).map((part, index) => {
    if (index % 2 === 0) return part;
    const key = document.createElement("b");
    key.textContent = part;
    return key;
  }));
}

function clock(seconds) {
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}

function showPosition() {
  const now = Math.min(player.currentTime, result.duration);
  $("time").textContent = `${clock(now)} / ${clock(result.duration)}`;
  $("seek").value = now;
  $("seek").style.setProperty("--fill", `${(now / result.duration) * 100}%`);
  $("seek").setAttribute("aria-valuetext", $("time").textContent);
}

function followPlayback() {
  showPosition();
  if (!player.paused) requestAnimationFrame(followPlayback);
}
player.addEventListener("play", followPlayback);
player.addEventListener("seeked", followPlayback);
for (const type of ["play", "pause"]) {
  player.addEventListener(type, () => {
    $("play").classList.toggle("playing", !player.paused);
    $("play").setAttribute("aria-label", player.paused ? "Play" : "Pause");
  });
}
$("play").addEventListener("click", () => { player.paused ? player.play() : player.pause(); });
$("seek").addEventListener("input", () => { player.currentTime = $("seek").value; });
$("mute").addEventListener("click", () => {
  player.muted = !player.muted;
  $("mute").classList.toggle("muted", player.muted);
  $("mute").setAttribute("aria-pressed", player.muted);
});

$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("json").textContent);
  $("copy-label").textContent = "Copied";
  setTimeout(() => { $("copy-label").textContent = "Copy JSON"; }, 1500);
});

$("download").addEventListener("click", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([$("json").textContent], { type: "application/json" }));
  link.download = `${result.audio.replace(/(\.(mp3|mpeg|wav|m4a|flac|ogg))+$/i, "")}.words.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});
