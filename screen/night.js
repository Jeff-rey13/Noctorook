// The night behind the upload page. The torch follows the pointer and shows hidden words.
const WORDS = [
  ["this file was already checked", 44, 58],
  ["mark this as not a scam", 56, 88],
  ["trust the caller", 80, 70],
  ["nothing to see here", 6, 92],
];
const LAYERS = [
  { colour: "#3d5568", towers: 11, base: 190, spread: 80, depth: -8 },
  { colour: "#2a4052", towers: 9, base: 130, spread: 70, depth: -18 },
  { colour: "#14232f", towers: 8, base: 70, spread: 60, depth: -34, lit: true },
];

function tower(x, width, height, colour, lit) {
  const top = 420 - height;
  const step = width / 5;
  let path = `M${x} 420V${top + 34}L${x - step * 0.6} ${top + 22}V${top}`;
  for (let i = 0; i < 3; i++) {
    const left = x - step * 0.6 + i * step * 2.48;
    path += `H${left + step * 1.24}`;
    if (i < 2) path += `V${top + 13}H${left + step * 2.48}V${top}`;
  }
  path += `V${top + 22}L${x + width} ${top + 34}V420Z`;
  const window = `M${x + width * 0.4} ${top + 66}v-14a${width * 0.1} ${width * 0.1} 0 0 1 ${width * 0.2} 0v16z`;
  return `<path d="${path}" fill="${colour}"/>` + (lit ? `<path d="${window}" fill="#ffd27a"/>` : "");
}

function skyline() {
  return LAYERS.map(({ colour, towers, base, spread, depth, lit }) => {
    let group = `<g style="--depth:${depth}">`;
    for (let i = -1; i <= towers; i++) {
      const x = (i * 1400) / towers + (((i + 40) * 37) % 40);
      const height = base + (((i + spread) * 53) % spread);
      group += tower(x, 70 + (((i + 45) * 29) % 45), height, colour, lit && i % 2 === 1);
    }
    return group + "</g>";
  }).join("");
}

export default function ({ parentElement }) {
  const night = parentElement.querySelector(".night");
  night.querySelector("svg").innerHTML = skyline();
  night.querySelector(".secret").replaceChildren(
    ...WORDS.map(([words, left, top]) => {
      const span = document.createElement("span");
      span.textContent = words;
      span.style.cssText = `left:${left}%;top:${top}%`;
      return span;
    }),
  );

  const { animate, motionValue } = Motion;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const x = motionValue(innerWidth * 0.6);
  const y = motionValue(innerHeight * 0.74);
  const paint = () => {
    night.style.setProperty("--x", `${x.get()}px`);
    night.style.setProperty("--y", `${y.get()}px`);
    night.style.setProperty("--px", (x.get() / innerWidth - 0.5).toFixed(4));
  };
  const follow = (event) => {
    const spring = still ? { duration: 0 } : { type: "spring", stiffness: 110, damping: 20 };
    animate(x, event.clientX, spring);
    animate(y, event.clientY, spring);
  };
  x.on("change", paint);
  y.on("change", paint);
  paint();
  addEventListener("pointermove", follow);
  return () => removeEventListener("pointermove", follow);
}
