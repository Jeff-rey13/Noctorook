// One page with its hidden lines marked in place. Words from the file only ever go in as text.
const SVG = "http://www.w3.org/2000/svg";
const WIDTH = 1000; // drawing units across the page
const LOWEST = 15; // hidden type can be too small to read, so never draw it lower than this
const HINTS = {
  pair: "The marked text is on the page, but only software can read it.",
  lens: "Move the glass over the page to look for yourself.",
};

const within = (value, low, high) => Math.min(Math.max(value, low), high);

const isOff = (line) => line.right < 0 || line.left > 1 || line.bottom < 0 || line.top > 1;

function drawLine(line, height) {
  const tall = Math.max((line.bottom - line.top) * height, LOWEST);
  const natural = line.text.length * tall * 0.45;
  const wide = within(Math.max((line.right - line.left) * WIDTH, natural), 20, WIDTH);
  const x = within(line.left * WIDTH, 0, WIDTH - wide);
  const y = within(line.top * height, 0, height - tall);
  const group = document.createElementNS(SVG, "g");
  if (isOff(line)) group.setAttribute("class", "off");

  const box = document.createElementNS(SVG, "rect");
  for (const [name, value] of Object.entries({ x, y, width: wide, height: tall, rx: 3 })) {
    box.setAttribute(name, value);
  }
  group.append(box);
  if (tall < wide * 2) { // a turned line is only marked, its words are in the list
    const words = document.createElementNS(SVG, "text");
    words.textContent = line.text;
    words.setAttribute("x", x + 4);
    words.setAttribute("y", y + tall * 0.78);
    words.setAttribute("font-size", tall * 0.8);
    words.setAttribute("textLength", wide - 8);
    words.setAttribute("lengthAdjust", "spacingAndGlyphs");
    group.append(words);
  }
  return group;
}

export default function ({ parentElement, data }) {
  const { animate, motionValue } = Motion;
  const find = (selector) => parentElement.querySelector(selector);
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const spring = (stiffness, damping) =>
    still ? { duration: 0 } : { type: "spring", stiffness, damping };
  const [stage, sheet, pill] = [".stage", ".seen", ".pill"].map(find);
  const buttons = [...parentElement.querySelectorAll("button")];

  for (const image of parentElement.querySelectorAll(".paper")) image.src = data.image;
  const height = WIDTH * data.ratio;
  for (const svg of parentElement.querySelectorAll("svg")) {
    svg.setAttribute("viewBox", `0 0 ${WIDTH} ${height}`);
    svg.replaceChildren(...data.hidden.map((line) => drawLine(line, height)));
  }

  const x = motionValue(0);
  const y = motionValue(0);
  const paint = () => {
    sheet.style.setProperty("--x", `${x.get()}px`);
    sheet.style.setProperty("--y", `${y.get()}px`);
  };
  x.on("change", paint);
  y.on("change", paint);

  const movePill = (options) => {
    const active = buttons.find((button) => button.getAttribute("aria-pressed") === "true");
    const { offsetLeft, offsetTop, offsetWidth, offsetHeight } = active;
    const place = { x: offsetLeft, y: offsetTop, width: offsetWidth, height: offsetHeight };
    animate(pill, place, options);
  };

  const show = (mode, options) => {
    stage.classList.toggle("lens", mode === "lens");
    const outside = data.hidden.some(isOff) ? " Dashed lines sit outside the paper." : "";
    find(".hint").textContent = HINTS[mode] + outside;
    for (const button of buttons) {
      button.setAttribute("aria-pressed", button.dataset.mode === mode);
    }
    movePill(options);
    if (mode === "pair") {
      const marks = parentElement.querySelectorAll(".read g");
      animate(marks, { opacity: [0, 1] }, { duration: still ? 0 : 0.6, delay: still ? 0 : 0.5 });
      return;
    }
    const first = data.hidden[0];
    x.jump(sheet.clientWidth * within((first.left + first.right) / 2, 0.1, 0.9));
    y.jump(sheet.clientWidth * data.ratio * within(first.top, 0.05, 0.95));
    paint();
    animate(find(".ring"), { scale: [0.4, 1], opacity: [0, 1] }, spring(260, 17));
  };

  for (const button of buttons) {
    button.onclick = () => show(button.dataset.mode, spring(380, 32));
  }
  sheet.onpointermove = (event) => {
    const box = sheet.getBoundingClientRect();
    animate(x, event.clientX - box.left, spring(420, 34));
    animate(y, event.clientY - box.top, spring(420, 34));
  };
  show("pair", { duration: 0 });
}
