export function setCurrentItem(list, index) {
  const next = Number.isInteger(index) ? list.children[index] : undefined;
  for (const item of list.children) {
    if (item === next) {
      if (item.getAttribute("aria-current") !== "step") item.setAttribute("aria-current", "step");
    } else if (item.hasAttribute("aria-current")) {
      item.removeAttribute("aria-current");
    }
  }
}
