"use strict";
const $ = (id) => document.getElementById(id);
const colors = [
  "#ffbd39",
  "#ff7b5b",
  "#ce93ff",
  "#22edc3",
  "#68bdff",
  "#fe709e",
  "#c0f557",
  "#ef94fd",
  "#fff16a",
  "#fa9566",
];
const ink = [
  "#a46100",
  "#ae3a29",
  "#9858ce",
  "#00866e",
  "#1474bd",
  "#c64278",
  "#688814",
  "#a555a6",
  "#987800",
  "#c65522",
];
const base = document.createElement("canvas"),
  ctx = base.getContext("2d");
const screenCanvas = $("screen"),
  pen = screenCanvas.getContext("2d");
let config,
  name = "",
  media = null,
  url = "",
  mode = "fusion",
  view = "boxes",
  selected = -1;
let runs = [],
  result = null,
  busy = false,
  cancel = false,
  settings = null,
  limit = 0;
let zoom = 1,
  dx = 0,
  dy = 0,
  scale = 1,
  ox = 0,
  oy = 0,
  dragging = null,
  ready = false;
const buttons = (parent) => [...$(parent).querySelectorAll("button")];
const statusText = (s, error = false) => {
  $("status").textContent = s;
  $("status").classList.toggle("error", error);
};
const isVideo = () => media instanceof HTMLVideoElement;
const filtered = () =>
  (result?.boxes || []).filter((b) => selected === -1 || b[5] === selected);
function params() {
  return {
    model: $("model").value,
    mode,
    conf: +$("conf").value / 100,
    iou: +$("iou").value / 100,
    tile: +$("tile").value,
    overlap: +$("overlap").value,
    enhance: +$("enhance").checked,
  };
}
function setMode(m) {
  mode = m;
  buttons("mode").forEach((b) =>
    b.classList.toggle("active", b.dataset.mode === mode),
  );
  $("tileOpts").hidden = mode === "full";
}
function dirty() {
  $("cv").value = params().conf.toFixed(2);
  $("iv").value = params().iou.toFixed(2);
  if (result) statusText("参数已调整，点击“重新检测”更新结果。");
}
function lock(flag) {
  busy = flag;
  for (const el of document.querySelectorAll(
    "aside input, aside select, #mode button, #defaults, #choose, #samples button",
  ))
    el.disabled = flag;
  $("working").hidden = !flag;
  $("run").classList.toggle("stop", flag && isVideo());
  $("run").disabled = flag ? !isVideo() || !ready : !ready;
  $("run").textContent = flag
    ? isVideo()
      ? "停止分析"
      : "检测中…"
    : runs.length
      ? "重新检测"
      : "开始检测";
  $("seek").disabled = flag || runs.length < 2;
  for (const b of document.querySelectorAll(".exports button"))
    b.disabled = flag || !result;
}
function paint(c, z) {
  const w = base.width,
    h = base.height;
  c.drawImage(base, 0, 0);
  if (view === "raw" || !result) return;
  const boxes = filtered();
  if (view === "heat") {
    c.fillStyle = "rgba(6,22,43,.42)";
    c.fillRect(0, 0, w, h);
    const r = Math.max(w, h) / 22;
    for (const [x, y, a, b] of boxes) {
      const u = (x + a) / 2,
        v = (y + b) / 2,
        g = c.createRadialGradient(u, v, 0, u, v, r);
      g.addColorStop(0, "#ff451dab");
      g.addColorStop(0.3, "#ffb80088");
      g.addColorStop(0.65, "#6fdebc44");
      g.addColorStop(1, "#19c9ff00");
      c.fillStyle = g;
      c.fillRect(u - r, v - r, 2 * r, 2 * r);
    }
    return;
  }
  c.lineWidth = Math.max(1.5 / z, 1.1);
  c.font = "bold " + 11 / z + "px sans-serif";
  for (const [x, y, a, b, score, id] of boxes) {
    c.strokeStyle = colors[id];
    c.strokeRect(x, y, a - x, b - y);
    if ($("tag").checked) {
      const s = config.labels[id] + " " + Math.round(score * 100) + "%";
      const tw = c.measureText(s).width + 6 / z,
        tx = Math.max(0, Math.min(w - tw, x)),
        ty = Math.max(0, y - 16 / z);
      c.fillStyle = colors[id];
      c.fillRect(tx, ty, tw, 16 / z);
      c.fillStyle = "#102430";
      c.fillText(s, tx + 3 / z, ty + 12 / z);
    }
  }
}
function draw() {
  const w = screenCanvas.clientWidth,
    h = screenCanvas.clientHeight,
    dpr = window.devicePixelRatio || 1;
  screenCanvas.width = w * dpr;
  screenCanvas.height = h * dpr;
  if (!ready || !w || !h) return;
  scale = Math.min(w / base.width, h / base.height) * zoom;
  const mx = Math.max(0, (base.width * scale - w) / 2),
    my = Math.max(0, (base.height * scale - h) / 2);
  dx = Math.min(mx, Math.max(-mx, dx));
  dy = Math.min(my, Math.max(-my, dy));
  ox = (w - base.width * scale) / 2 + dx;
  oy = (h - base.height * scale) / 2 + dy;
  pen.setTransform(dpr * scale, 0, 0, dpr * scale, dpr * ox, dpr * oy);
  paint(pen, scale);
  $("reset").textContent = Math.round(100 * zoom) + "%";
  $("badge").textContent =
    (isVideo() ? (result?.time ?? media.currentTime).toFixed(1) + " s · " : "") +
    (view === "raw"
      ? "原始画面"
      : result
        ? (settings.mode === "full" ? "整图" : "切片融合") +
          " · " +
          (selected === -1 ? "全部类别" : config.labels[selected])
        : "待检测");
}
function magnify(f, x = 0, y = 0) {
  const next = Math.max(1, Math.min(8, zoom * f));
  dx = x + ((dx - x) * next) / zoom;
  dy = y + ((dy - y) * next) / zoom;
  zoom = next;
  $("tip").hidden = true;
  draw();
}
function reset() {
  dx = dy = 0;
  zoom = 1;
  draw();
}
function count() {
  const boxes = result?.boxes || [],
    arr = config.labels.map(() => 0);
  for (const b of boxes) arr[b[5]]++;
  if (!arr[selected]) selected = -1;
  $("total").textContent = result ? boxes.length : "—";
  $("tiny").textContent = result
    ? boxes.filter(([x, y, a, b]) => (a - x) * (b - y) < config.small).length
    : "—";
  $("types").textContent = result ? arr.filter(Boolean).length : "—";
  $("elapsed").textContent = result
    ? result.passes + " 次推理 · " + result.ms + " ms"
    : "";
  $("counts").replaceChildren();
  arr
    .map((n, i) => ({ n, i }))
    .filter((o) => o.n)
    .sort((a, b) => b.n - a.n)
    .forEach(({ n, i }) => {
      const b = document.createElement("button");
      b.innerHTML = "<i></i><div></div><span><em></em></span><b></b>";
      b.querySelector("i").style.background = colors[i];
      b.querySelector("div").textContent = config.labels[i];
      b.querySelector("em").style.cssText =
        "background:" + ink[i] + ";width:" + (100 * n) / Math.max(...arr) + "%";
      b.querySelector("b").textContent = n;
      b.classList.toggle("active", selected === i);
      b.onclick = () => {
        selected = selected === i ? -1 : i;
        if (view === "raw") setView("boxes");
        count();
      };
      $("counts").append(b);
    });
  if (!boxes.length)
    $("counts").textContent = result
      ? "未检出目标，可尝试降低阈值。"
      : "等待检测";
  if (isVideo()) {
    const values = runs.map((r) => r.boxes.length);
    $("prog").textContent = "已分析 " + runs.length + " / " + limit + " 帧";
    $("progress").value = runs.length / (limit || 1);
    $("vstats").textContent = values.length
      ? "峰值 " +
        Math.max(...values) +
        " · 均值 " +
        (values.reduce((a, b) => a + b, 0) / values.length).toFixed(1)
      : "";
    $("seek").max = Math.max(0, runs.length - 1);
    $("seek").value = Math.max(0, runs.indexOf(result));
  }
  draw();
}
function setView(v) {
  view = v;
  buttons("view").forEach((b) =>
    b.classList.toggle("active", b.dataset.view === view),
  );
  draw();
}
function waitEvent(obj, event) {
  return new Promise((resolve, reject) => {
    const clean = () => {
      clearTimeout(timer);
      obj.removeEventListener(event, ok);
      obj.removeEventListener("error", fail);
    };
    const ok = () => {
      clean();
      resolve();
    };
    const fail = () => {
      clean();
      reject(Error("媒体加载失败，请确认文件完整、浏览器支持该格式。"));
    };
    const timer = setTimeout(fail, 18000);
    obj.addEventListener(event, ok);
    obj.addEventListener("error", fail);
  });
}
async function frame(time) {
  if (
    isVideo() &&
    (media.seeking || Math.abs(media.currentTime - time) > 0.0001)
  ) {
    const done = waitEvent(media, "seeked");
    media.currentTime = time;
    await done;
  }
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, base.width, base.height);
  ctx.drawImage(media, 0, 0);
}
async function load(source, title, key = "") {
  if (busy) return;
  $("empty").hidden = true;
  ready = false;
  runs = [];
  result = null;
  media = null;
  selected = -1;
  limit = 0;
  lock(true);
  count();
  statusText("正在载入 " + title);
  $("timeline").hidden = $("interval").hidden = true;
  $("size").textContent = "";
  $("badge").hidden = false;
  $("badge").textContent = "载入中";
  if (url) URL.revokeObjectURL(url);
  const video = source instanceof File && source.type.startsWith("video/");
  name = title;
  buttons("samples").forEach((b) =>
    b.classList.toggle("active", b.dataset.key === key),
  );
  try {
    media = video ? document.createElement("video") : new Image();
    const done = waitEvent(media, video ? "loadeddata" : "load");
    if (video) {
      media.muted = true;
      media.preload = "auto";
    }
    media.src =
      typeof source === "string" ? source : (url = URL.createObjectURL(source));
    await done;
    const w = video ? media.videoWidth : media.naturalWidth,
      h = video ? media.videoHeight : media.naturalHeight;
    if (!w || !h || w * h > 32000000 || Math.max(w, h) > 16000)
      throw Error("请使用 3200 万像素以内且最长边不超过 16000 的图像。");
    if (video && (!isFinite(media.duration) || media.duration <= 0))
      throw Error("无法读取视频时长。");
    base.width = w;
    base.height = h;
    await frame(0);
    ready = true;
    $("timeline").hidden = $("interval").hidden = !video;
    $("size").textContent =
      w +
      " × " +
      h +
      " px" +
      (video ? " · " + media.duration.toFixed(1) + " 秒" : "");
    reset();
    setView("boxes");
    lock(false);
    if (video) {
      setMode("full");
      count();
      statusText(name + " · 请设置采样间隔，点击开始检测。");
    } else await detect();
  } catch (e) {
    $("empty").hidden = false;
    $("badge").textContent = "载入失败";
    statusText(e.message, true);
    lock(false);
  }
}
const blobOf = (c) =>
  new Promise((resolve, reject) =>
    c.toBlob(
      (b) => (b ? resolve(b) : reject(Error("画面编码失败，请缩小图像。"))),
      "image/png",
    ),
  );
async function detect() {
  if (busy) {
    if (isVideo()) {
      cancel = true;
      $("run").textContent = "正在停止…";
    }
    return;
  }
  if (!ready) return;
  const video = isVideo(),
    step = +$("interval").value;
  limit = video ? Math.min(600, Math.ceil(media.duration / step)) : 1;
  cancel = false;
  runs = [];
  result = null;
  settings = params();
  selected = -1;
  setView("boxes");
  lock(true);
  count();
  statusText(name + " · 正在分析");
  try {
    for (let i = 0; i < limit && !cancel; i++) {
      const time = i * step;
      $("working").textContent = video
        ? "分析中 " + (i + 1) + " / " + limit
        : "正在检测…";
      await frame(time);
      result = null;
      draw();
      const response = await fetch("/detect?" + new URLSearchParams(settings), {
        method: "POST",
        headers: { "X-Local-Frame": "1" },
        body: await blobOf(base),
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.error || "检测失败");
      if (data.model !== settings.model) throw Error("返回的模型与本次选择不符。");
      showModel(data.backend);
      result = { ...data, time };
      runs.push(result);
      count();
    }
    statusText(
      name +
        " · " +
        (cancel
          ? "已停止"
          : video && media.duration > 600 * step
            ? "已达到 600 帧上限"
            : "检测完成") +
        " · " +
        (settings.mode === "full" ? "整图检测" : "切片融合") +
        (settings.enhance ? " + 局部增强" : ""),
    );
  } catch (e) {
    if (runs.length) {
      result = runs.at(-1);
      await frame(result.time);
      count();
    }
    statusText(
      e.message === "Failed to fetch"
        ? "连接失败，请检查启动窗口是否仍在运行。"
        : e.message,
      true,
    );
  } finally {
    lock(false);
  }
}
function exportName(ext) {
  return (
    name.replace(/\.[^.]+$/, "") +
    "_" +
    settings.model +
    "_" +
    settings.mode +
    "_" +
    Date.now() +
    "." +
    ext
  );
}
function download(blob, filename) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
$("savePng").onclick = async () => {
  const c = document.createElement("canvas");
  c.width = base.width;
  c.height = base.height;
  paint(c.getContext("2d"), Math.min(1, 1280 / base.width));
  const filename = exportName("png");
  download(await blobOf(c), filename);
};
$("saveJson").onclick = () =>
  download(
    new Blob(
      [
        JSON.stringify(
          {
            source: name,
            version: config.version,
            model: config.models[settings.model].title,
            width: base.width,
            height: base.height,
            labels: config.labels,
            fields: ["x1", "y1", "x2", "y2", "confidence", "class_id"],
            settings,
            frames: runs,
          },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    ),
    exportName("json"),
  );
$("saveCsv").onclick = () => {
  const lines = [
    "采样序号,视频秒,本帧目标数,类别,置信度,x1,y1,x2,y2,微小目标,耗时毫秒,模式,置信阈值,去重IoU,边长,重叠率,增强,模型",
  ];
  runs.forEach(({ time, boxes, ms }, i) => {
    const head = [i + 1, time, boxes.length],
      tail = [
        ms,
        settings.mode,
        settings.conf,
        settings.iou,
        settings.tile,
        settings.overlap,
        settings.enhance,
        config.models[settings.model].title,
      ];
    if (!boxes.length)
      lines.push([...head, "", "", "", "", "", "", "", ...tail].join(","));
    for (const [x, y, a, b, p, id] of boxes)
      lines.push(
        [
          ...head,
          config.labels[id],
          p.toFixed(5),
          ...[x, y, a, b].map((v) => v.toFixed(2)),
          +((a - x) * (b - y) < config.small),
          ...tail,
        ].join(","),
      );
  });
  download(
    new Blob(["\uFEFF" + lines.join("\r\n")], {
      type: "text/csv;charset=utf-8",
    }),
    exportName("csv"),
  );
};
$("seek").onchange = async () => {
  if (busy || !runs.length) return;
  const target = runs[+$("seek").value];
  lock(true);
  $("run").disabled = true;
  $("working").textContent = "回看中…";
  try {
    await frame(target.time);
    result = target;
    count();
  } catch (e) {
    statusText(e.message, true);
  } finally {
    lock(false);
  }
};
$("run").onclick = detect;
$("choose").onclick = () => $("file").click();
$("file").onchange = (e) => {
  const f = e.target.files[0];
  if (f) load(f, f.name);
  e.target.value = "";
};
window.ondragover = (e) => e.preventDefault();
window.ondrop = (e) => {
  e.preventDefault();
  const f = e.dataTransfer.files[0];
  if (f && config) load(f, f.name);
};
$("help").onclick = () => $("manual").showModal();
$("close").onclick = () => $("manual").close();
$("all").onclick = () => {
  selected = -1;
  count();
};
$("tag").onchange = draw;
buttons("view").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
buttons("mode").forEach(
  (b) =>
    (b.onclick = () => {
      setMode(b.dataset.mode);
      dirty();
    }),
);
document
  .querySelectorAll("aside input,aside select:not(#model)")
  .forEach((el) => (el.oninput = dirty));
$("defaults").onclick = () => {
  setMode(isVideo() ? "full" : "fusion");
  for (const [id, v] of Object.entries({
    conf: 25,
    iou: 50,
    tile: 640,
    overlap: 0.2,
    interval: 1,
  }))
    $(id).value = v;
  $("enhance").checked = false;
  dirty();
};
$("plus").onclick = () => magnify(1.4);
$("minus").onclick = () => magnify(1 / 1.4);
$("reset").onclick = reset;
$("expand").onclick = () =>
  document.fullscreenElement
    ? document.exitFullscreen()
    : $("stage").requestFullscreen();
screenCanvas.ondblclick = reset;
screenCanvas.onwheel = (e) => {
  if (!ready) return;
  e.preventDefault();
  magnify(
    e.deltaY > 0 ? 1 / 1.15 : 1.15,
    e.offsetX - screenCanvas.clientWidth / 2,
    e.offsetY - screenCanvas.clientHeight / 2,
  );
};
screenCanvas.onpointerdown = (e) => {
  screenCanvas.setPointerCapture(e.pointerId);
  dragging = [e.clientX - dx, e.clientY - dy];
  $("tip").hidden = true;
};
screenCanvas.onlostpointercapture = () => (dragging = null);
screenCanvas.onpointerleave = () => ($("tip").hidden = true);
screenCanvas.onpointermove = (e) => {
  if (dragging) {
    dx = e.clientX - dragging[0];
    dy = e.clientY - dragging[1];
    draw();
    return;
  }
  const x = (e.offsetX - ox) / scale,
    y = (e.offsetY - oy) / scale,
    t = $("tip");
  const b =
    view !== "raw" &&
    filtered().find((a) => x >= a[0] && x <= a[2] && y >= a[1] && y <= a[3]);
  t.hidden = !b;
  if (b) {
    t.textContent =
      config.labels[b[5]] +
      " · " +
      (100 * b[4]).toFixed(1) +
      "% · " +
      Math.round(b[2] - b[0]) +
      " × " +
      Math.round(b[3] - b[1]);
    t.style.left =
      Math.max(
        0,
        Math.min(e.offsetX + 12, screenCanvas.clientWidth - t.offsetWidth),
      ) + "px";
    t.style.top = Math.max(0, e.offsetY - 36) + "px";
  }
};
new ResizeObserver(draw).observe($("stage"));
function showModel(backend) {
  const model = config.models[$("model").value];
  config.labels = model.labels;
  $("engine").textContent = model.title + (backend ? " · " + backend : "");
}
$("model").onchange = () => {
  runs = [];
  result = settings = null;
  selected = -1;
  limit = 0;
  $("tip").hidden = true;
  showModel();
  setView("boxes");
  count();
  lock(false);
  if (ready && !isVideo()) return detect();
  statusText(ready ? "已切换模型，点击开始检测以重新分析视频。" : "请选择本地图片或视频。");
};
async function init() {
  lock(true);
  config = await (await fetch("/config")).json();
  for (const [id, model] of Object.entries(config.models)) {
    const scope = id === "yolo26s" ? "车辆" : "综合";
    const title = model.title + " · " + scope + " " + model.labels.length + " 类";
    $("model").add(new Option(title, id));
  }
  $("model").value = config.defaultModel;
  $("model").title = "切换将清空旧结果，图片自动重检，视频需重新开始。";
  for (const [title, key] of config.samples) {
    const b = document.createElement("button"),
      img = new Image();
    img.src = "/sample/" + key;
    img.alt = "";
    b.dataset.key = key;
    b.append(img, title);
    b.onclick = () => load("/sample/" + key, title + " · VisDrone", key);
    $("samples").append(b);
  }
  $("empty").onclick = () => $("file").click();
  showModel(config.backend);
  $("examples").hidden = !config.samples.length;
  lock(false);
  if (config.samples.length) buttons("samples")[0].click();
  else {
    $("empty").hidden = false;
    $("badge").hidden = true;
    statusText("模型已就绪，选择本地文件开始检测。");
    count();
  }
}
init().catch((e) => statusText("启动失败，请重新运行程序。" + e.message, true));
