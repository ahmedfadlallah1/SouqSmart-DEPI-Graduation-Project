import { useRef, useState } from "react";
import { saveProfile } from "../api.js";
import AccountAvatar from "../components/AccountAvatar.jsx";
import Icon from "../components/Icon.jsx";
import { usePrefs } from "../preferences.jsx";
import { encodeAvatar, profilePayload, profileDraft } from "./profileForm.mjs";

const categories = ["phones", "laptops", "headphones"];

export default function ProfilePage({ user, onSaved }) {
  const { t, label, price } = usePrefs();
  const [editing, setEditing] = useState(null);
  const [draft, setDraft] = useState(null);
  const [avatar, setAvatar] = useState(undefined);
  const [busy, setBusy] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const nameInput = useRef(null);
  const categoryInput = useRef(null);
  const fileInput = useRef(null);
  const camera = useRef(null);

  function openEdit(section) {
    setDraft(profileDraft(user));
    setAvatar(undefined);
    setEditing(section);
    setNotice("");
    setError("");
    requestAnimationFrame(() => (section === "identity" ? nameInput : categoryInput).current?.focus());
  }
  function cancel() {
    setEditing(null);
    setDraft(null);
    setAvatar(undefined);
    setError("");
  }
  function change(field, event) {
    const value = event.target.value;
    setDraft(form => ({ ...form, [field]: value }));
  }
  async function choosePhoto(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError("");
    setNotice("");
    setProcessing(true);
    try {
      const next = await encodeAvatar(file);
      if (!editing) {
        setDraft(profileDraft(user));
        setEditing("identity");
      }
      setAvatar(next);
      camera.current?.focus();
    } catch { setError("image"); }
    finally { setProcessing(false); }
  }
  async function save(event) {
    event.preventDefault();
    if (!editing || busy || processing) return;
    let payload;
    try { payload = profilePayload(draft, avatar, editing); }
    catch (problem) { setError(problem.message); return; }
    setBusy(true);
    setError("");
    try {
      const result = await saveProfile(payload);
      onSaved(result);
      cancel();
      setNotice(editing);
    } catch { setError("save"); }
    finally { setBusy(false); }
  }
  const errorText = {
    image: t("Choose a readable JPG, PNG or WebP image up to 8 MB.", "اختار صورة JPG أو PNG أو WebP سليمة وحجمها مايزيدش عن ٨ ميجابايت."),
    budget: t("Enter a whole budget from 1 to 10,000,000 EGP, or leave it blank.", "اكتب ميزانية بالجنيه من ١ لحد ١٠ مليون من غير كسور، أو سيبها فاضية."),
    brands: t("Enter up to 10 brands, with at most 40 characters per brand.", "اكتب لحد ١٠ ماركات، وكل اسم لحد ٤٠ حرف."),
    save: t("Changes were not saved. Your edits are still here. Try again.", "التغييرات متحفظتش. اللي كتبته لسه موجود. جرّب الحفظ تاني."),
  };
  const empty = t("Not set", "مش محدد");
  const hasPreferences = Boolean(user.favorite_category || user.usual_budget_egp || user.favorite_brands?.length);
  const shown = { ...user, name: editing === "identity" ? draft.displayName : user.name, avatar: avatar === undefined ? user.avatar : avatar };
  const photoLabel = t("Change picture", "تغيير الصورة");
  function sectionMessages(section) {
    return <>
      {error && (editing === section || (!editing && section === "identity"))
        && <p className="error" role="alert">{errorText[error]}</p>}
      {notice === section && <p className="profile-success" role="status">{t("Changes saved.", "التغييرات اتحفظت.")}</p>}
    </>;
  }
  function actions() {
    return <div className="profile-actions">
      <button type="submit" disabled={busy || processing}>
        {busy ? t("Saving…", "جاري الحفظ…") : error === "save" ? t("Try saving again", "جرّب الحفظ تاني") : t("Save changes", "حفظ التغييرات")}
      </button>
      <button type="button" className="secondary" disabled={busy || processing} onClick={cancel}>{t("Cancel", "إلغاء")}</button>
    </div>;
  }
  return <main className="page profile-page">
    <h1 className="profile-page-title">{t("Profile", "الملف الشخصي")}</h1>
    <form className="profile-layout" onSubmit={save}>
      <section className="card profile-card profile-account-card" aria-labelledby="profile-identity-title">
        <div className="profile-identity">
          <div className="profile-avatar-control">
            <AccountAvatar user={shown} large />
            <input ref={fileInput} type="file" hidden accept="image/jpeg,image/png,image/webp" onChange={choosePhoto} />
            <button type="button" className="profile-camera" ref={camera} aria-label={photoLabel} title={photoLabel}
              disabled={busy || processing || editing === "preferences"} onClick={() => fileInput.current?.click()}>
              <Icon name="camera" size={18} />
            </button>
          </div>
          <div className="profile-identity-text">
            <h2 id="profile-identity-title" dir="auto">{user.name || t("Your account", "حسابك")}</h2>
            <bdi className="profile-email" dir="ltr">{user.email}</bdi>
            {typeof avatar === "string" && <small role="status">{t("New picture preview", "معاينة الصورة الجديدة")}</small>}
          </div>
          {!editing && <button type="button" className="secondary profile-edit" onClick={() => openEdit("identity")}>
            {t("Edit profile", "تعديل الملف الشخصي")}
          </button>}
        </div>
        {editing === "identity" && <fieldset disabled={busy || processing} className="profile-fields">
          <label>{t("Display name", "اسم العرض")}
            <input ref={nameInput} name="displayName" autoComplete="name" dir="auto" maxLength={80}
              value={draft.displayName} onChange={event => change("displayName", event)} />
          </label>
          {shown.avatar && <button type="button" className="secondary profile-reset-photo"
            onClick={() => {setAvatar(null); setError("");}}>
            {user.picture ? t("Use Google picture", "استخدم صورة Google") : t("Use initials", "استخدم أول حرف من الاسم")}
          </button>}
        </fieldset>}
        {sectionMessages("identity")}
        {editing === "identity" && actions()}
      </section>
      <section className="card profile-card" aria-labelledby="profile-shopping-title">
        <div className="profile-section-head"><h2 id="profile-shopping-title">{t("Shopping preferences", "تفضيلات التسوق")}</h2>
          {!editing && <button type="button" className="secondary" onClick={() => openEdit("preferences")}>
            {hasPreferences ? t("Edit preferences", "تعديل التفضيلات") : t("Add preferences", "إضافة تفضيلات")}
          </button>}
        </div>
        {editing === "preferences" ? <>
          <p className="small">{t("Optional. These settings don’t change what you ask for in chat.", "اختيارية. التفضيلات دي ما بتغيّرش طلبك في الشات.")}</p>
          <fieldset disabled={busy} className="profile-fields">
            <label>{t("Favorite category", "الفئة المفضّلة")}
              <select ref={categoryInput} value={draft.category} onChange={event => change("category", event)}>
                <option value="">{empty}</option>
                {categories.map(category => <option key={category} value={category}>{label(category)}</option>)}
              </select>
            </label>
            <label>{t("Usual budget (EGP)", "الميزانية المعتادة (جنيه)")}
              <input inputMode="numeric" dir="ltr" maxLength={16} value={draft.budget} onChange={event => change("budget", event)} />
            </label>
            <label>{t("Favorite brands", "الماركات المفضّلة")}
              <input dir="auto" value={draft.brands} maxLength={420} onChange={event => change("brands", event)}
                placeholder={t("Separate names with commas", "افصل بين الأسماء بفاصلة")} />
            </label>
          </fieldset>
          {sectionMessages("preferences")}
          {actions()}
        </> : <>
          {hasPreferences ? <dl className="profile-preferences">
            <div><dt>{t("Favorite category", "الفئة المفضّلة")}</dt><dd>{user.favorite_category ? label(user.favorite_category) : empty}</dd></div>
            <div><dt>{t("Usual budget", "الميزانية المعتادة")}</dt><dd><bdi>{user.usual_budget_egp == null ? empty : price(user.usual_budget_egp)}</bdi></dd></div>
            <div><dt>{t("Favorite brands", "الماركات المفضّلة")}</dt><dd>{user.favorite_brands?.length ? user.favorite_brands.map(brand => <bdi className="status-chip" key={brand}>{brand}</bdi>) : empty}</dd></div>
          </dl> : <p className="small">{t("No shopping preferences yet.", "لسه مفيش تفضيلات تسوق محفوظة.")}</p>}
          {sectionMessages("preferences")}
        </>}
      </section>
    </form>
  </main>;
}
