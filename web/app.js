const $ = (id) => document.getElementById(id);
const form = $("form"), drop = $("drop"), audioInput = $("audio"), player = $("player");
let settings = { max_upload_mb: 200, low_confidence: 0.35 };
let result = null;
let wordButtons = [];
let current = -1;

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
    setStatus(error instanceof TypeError ? "The server is not reachable. Run Start.cmd again." : error.message, true);
  } finally {
    clearInterval(timer);
    $("submit").disabled = false;
  }
});

function showResult(data, file) {
  result = data;
  current = -1;
  $("total").textContent = data.total_words;
  $("duration").textContent = data.duration;
  $("json").textContent = JSON.stringify(data, null, 2);
  if (player.src) URL.revokeObjectURL(player.src);
  player.src = URL.createObjectURL(file);

  wordButtons = data.words.map((entry) => {
    const button = document.createElement("button");
    const time = document.createElement("small");
    button.type = "button";
    button.className = "word";
    button.classList.toggle("low", entry.confidence < settings.low_confidence);
    time.textContent = `${entry.start.toFixed(2)}–${entry.end.toFixed(2)}`;
    button.append(entry.word, time);
    button.addEventListener("click", () => { player.currentTime = entry.start; player.play(); });
    return button;
  });
  $("words").replaceChildren(...wordButtons);

  const low = wordButtons.filter((button) => button.classList.contains("low")).length;
  $("review").hidden = low === 0;
  $("review").textContent = `${low} outlined ${low === 1 ? "word" : "words"} matched the audio less clearly. Click to listen and check.`;
  $("result").hidden = false;
  $("result").scrollIntoView({ block: "start" });
}

function highlight() {
  if (!result) return;
  const now = player.currentTime;
  const index = result.words.findIndex((entry) => now >= entry.start && now < entry.end);
  if (index !== current) {
    wordButtons[current]?.classList.remove("now");
    wordButtons[index]?.classList.add("now");
    const list = $("words"), word = wordButtons[index];
    if (word && (word.offsetTop < list.scrollTop + list.offsetTop
        || word.offsetTop + word.offsetHeight > list.scrollTop + list.offsetTop + list.clientHeight)) {
      list.scrollTop = word.offsetTop - list.offsetTop;
    }
    current = index;
  }
  if (!player.paused) requestAnimationFrame(highlight);
}
player.addEventListener("play", highlight);
player.addEventListener("seeked", highlight);

$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("json").textContent);
  $("copy").textContent = "Copied";
  setTimeout(() => { $("copy").textContent = "Copy JSON"; }, 1500);
});

$("download").addEventListener("click", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([$("json").textContent], { type: "application/json" }));
  link.download = `${result.audio.replace(/(\.(mp3|mpeg|wav|m4a|flac|ogg))+$/i, "")}.words.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});
