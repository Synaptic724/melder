// The page is complete without this file: it only opens the phone menu and copies code.
const menu = document.querySelector("#menu-toggle");
const side = document.querySelector("#side");

function setMenu(open) {
  side.classList.toggle("open", open);
  menu.setAttribute("aria-expanded", String(open));
}
menu.hidden = false;
menu.addEventListener("click", () => {
  const open = !side.classList.contains("open");
  setMenu(open);
  if (open) side.querySelector("a").focus();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && side.classList.contains("open")) {
    setMenu(false);
    menu.focus();
  }
});
document.addEventListener("click", (event) => {
  if (!menu.contains(event.target) && (!side.contains(event.target) || event.target.closest("a"))) setMenu(false);
});
side.addEventListener("focusout", (event) => {
  if (event.relatedTarget && !side.contains(event.relatedTarget)) setMenu(false);
});

for (const block of document.querySelectorAll("[data-copy]")) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Copy";
  button.setAttribute("aria-label", block.dataset.copy);
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(block.querySelector("pre").textContent);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Not copied";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 2000);
  });
  block.append(button);
}
