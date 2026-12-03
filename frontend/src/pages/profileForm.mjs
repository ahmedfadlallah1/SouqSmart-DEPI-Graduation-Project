export function profileDraft(user) {
  return {
    displayName: user.name || "",
    category: user.favorite_category || "",
    budget: user.usual_budget_egp == null ? "" : String(user.usual_budget_egp),
    brands: (user.favorite_brands || []).join(", "),
  };
}
export function profilePayload(draft, avatar, section) {
  const identity = { display_name: draft.displayName.trim(), ...(avatar !== undefined ? { avatar } : {}) };
  if (section === "identity") return identity;
  const raw = draft.budget.trim().replace(/[٠-٩۰-۹]/g, char => String(char.charCodeAt(0) & 15))
    .replace(/[,٬\s]/g, "");
  if (raw && (!/^\d+$/.test(raw) || Number(raw) < 1 || Number(raw) > 10_000_000)) throw new Error("budget");
  const brands = draft.brands.split(/[,،]/).map(brand => brand.trim()).filter(Boolean);
  if (brands.length > 10 || brands.some(brand => brand.length > 40)) throw new Error("brands");
  const preferences = {
    favorite_category: draft.category || null,
    usual_budget_egp: raw ? Number(raw) : null,
    favorite_brands: brands,
  };
  return section === "preferences" ? preferences : { ...identity, ...preferences };
}

export async function encodeAvatar(file) {
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 8 * 1024 * 1024) throw new Error("Invalid photo");
  const image = await createImageBitmap(file);
  try {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 256;
    const ctx = canvas.getContext("2d");
    const edge = Math.min(image.width, image.height);
    if (!edge || !ctx) throw new Error("Invalid image");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, 256, 256);
    ctx.drawImage(image, (image.width - edge) / 2, (image.height - edge) / 2, edge, edge, 0, 0, 256, 256);
    return canvas.toDataURL("image/jpeg", 0.85);
  } finally { image.close(); }
}
