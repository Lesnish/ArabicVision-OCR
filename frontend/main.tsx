/// <reference path="./files.d.ts" />
import "./style.css";
import { Brand, Seal } from "./identity";
import {
  Moon,
  Star,
  Sun,
  LogOut,
  Languages,
  BookOpen,
  ChartColumn,
  History,
  ScanLine,
  ImageUp,
  ArrowRight,
  Copy,
  Download,
  FileText,
  Trash2,
  Printer,
  Eye,
  EyeOff,
  ChevronDown,
  Check,
  PencilLine,
  RotateCcw,
  Sparkle,
  SlidersHorizontal,
  Images,
  Search,
  X,
} from "lucide-react";
type Segment = {
  source: string;
  choices: string[];
  continuation?: boolean;
  warnings: string[];
};
type Translation = {
  previous?: string;
  id: number;
  result: string;
  segments: Segment[];
};
import Analytics from "./Analytics";
import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
type User = {
  definitions?: number;
  login: string;
  words: number;
  versions?: string[];
};
type Item = {
  word: string;
  ru: string;
  edits: number;
  similarity: number;
  frequency: number;
};
import Workspace, { DocumentImage, Rows } from "./Workspace";
export type Scan = {
  text: string;
  engine: string;
  ms: number;
  width: number;
  height: number;
  lines: {
    text: string;
    box: number[];
    review?: boolean;
    source?: string;
    choices?: { text: string; source: string }[];
  }[];
};
type Entry = {
  id: number;
  source: string;
  result: string;
  favorite: boolean;
  paragraph: boolean;
  created: string;
};
const tabs = ["Перевод", "Словарь", "История", "Аналитика"];
async function api(path: string, body?: object, method = "POST") {
  const r = await fetch(
    path,
    method === "DELETE"
      ? { method }
      : body instanceof FormData
        ? { method: "POST", body }
        : body
          ? {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(body),
            }
          : {},
  );
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    if (r.status === 401 && !path.startsWith("/account"))
      window.dispatchEvent(new Event("expired"));
    if (r.status === 403 && path === "/account/login") {
      const error = Error(data.detail);
      error.name = "PasswordChange";
      throw error;
    }
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Проверьте длину текста и формат данных",
    );
  }
  return data;
}
function App() {
  const [changePassword, setChangePassword] = useState(false);
  const [ready, setReady] = useState(false);
  const [visible, show] = useState(false);
  const [translation, translated] = useState<Translation>();
  const [pieces, setPieces] = useState<string[]>([]);
  const [saved, remember] = useState("");
  const [savedPieces, setSavedPieces] = useState<string[]>([]);
  const [manual, setManual] = useState(false);
  const [user, setUser] = useState<User>(),
    [tab, setTab] = useState(0),
    [dark, setDark] = useState(localStorage.theme === "dark");
  const [busy, setBusy] = useState(""),
    [msg, note] = useState(""),
    [reg, setReg] = useState(false);
  const [src, setSrc] = useState(""),
    [out, output] = useState(""),
    [past, history] = useState<Entry[]>([]);
  const [favorites, stars] = useState(false),
    [cursor, more] = useState<number | null>(null);
  const [searched, done] = useState("");
  async function loadHistory(term: string, starred: boolean, before?: number) {
    const params = new URLSearchParams({ q: term, favorites: String(starred) });
    if (before) params.set("before", String(before));
    const page: { items: Entry[]; next: number | null } = await api(
      "/history/page?" + params,
    );
    history((old) => (before ? [...old, ...page.items] : page.items));
    more(page.next);
    stars(starred);
    done(term);
  }
  async function removeEntry(item: Entry) {
    if (
      !window.confirm(
        "Удалить этот перевод из истории? Отменить удаление нельзя.",
      )
    )
      return;
    if (translation?.id === item.id && !discard()) return;
    await api("/history/" + item.id, undefined, "DELETE");
    history((old) => old.filter((r) => r.id !== item.id));
    if (translation?.id === item.id) {
      clearOutput();
      setManual(false);
    }
    if (past.length === 1 && cursor) await loadHistory(searched, favorites);
  }
  async function favorite(item: Entry) {
    await api("/history/" + item.id + "/favorite", {
      favorite: !item.favorite,
    });
    history((old) =>
      favorites
        ? old.filter((r) => r.id !== item.id)
        : old.map((r) =>
            r.id === item.id ? { ...r, favorite: !item.favorite } : r,
          ),
    );
    if (favorites && past.length === 1 && cursor)
      await loadHistory(searched, true);
  }
  const [results, setResults] = useState<
    { id: string; label: string; result?: Scan; error?: string }[]
  >([]);
  const [pdf, setPdf] = useState<{ file: File; page: number; count: number }>();
  const [paragraph, setParagraph] = useState(false);
  const [file, pick] = useState<File>(),
    [url, preview] = useState(""),
    [scan, scanned] = useState<Scan>(),
    [mode, choose] = useState("auto"),
    [bodyOnly, crop] = useState(false),
    [clean, bw] = useState(false);
  const [items, hints] = useState<Record<string, Item[]>>({}),
    [q, query] = useState(""),
    [filter, find] = useState("");
  const [view, setView] = useState<"reader" | "studio">();
  const [index, select] = useState(0);
  const [typing, setTyping] = useState(false);
  const linked =
    !!scan?.lines.length &&
    src === scan.text &&
    scan.lines.length === src.split("\n").length;
  const paired =
    (!!translation || !!out.trim()) &&
    !paragraph &&
    src.split("\n").length === out.split("\n").length;
  const validIndex = index < src.split("\n").length ? index : 0;
  const discard = () =>
    !translation ||
    saved === out ||
    window.confirm("Заменить текст и потерять несохранённые правки?");
  const versions = user?.versions || [];
  const controls = [Languages, BookOpen, History, ChartColumn];
  function signedIn(u: User) {
    setChangePassword(false);
    setUser(u);
    choose(u.versions?.includes("V3") ? "auto-v3" : "auto");
  }
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    if (translation && saved !== out)
      window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [translation, saved, out]);
  function clearOutput() {
    output("");
    translated(undefined);
    setManual(false);
    setPieces([]);
    remember("");
  }
  function applyVariant(n: number, value: string) {
    const combined = pieces
      .map((v, i) => (translation?.segments[i].continuation ? " " : "\n") + v)
      .join("")
      .trim();
    if (
      combined !== out &&
      !window.confirm(
        "Восстановить машинный перевод и применить вариант? Ручные изменения будут заменены.",
      )
    )
      return;
    const values = pieces.map((v, i) => (i === n ? value : v));
    setPieces(values);
    output(
      values
        .map((v, i) => (translation?.segments[i].continuation ? " " : "\n") + v)
        .join("")
        .trim(),
    );
    note("");
  }
  async function getTranslation() {
    if (!discard()) return;
    const t: Translation = await api(
      "/translate?variants=true&paragraph=" + paragraph,
      { text: src },
    );
    if (window.innerWidth <= 740)
      requestAnimationFrame(() =>
        document
          .querySelector(".outputpanel")
          ?.scrollIntoView({ block: "start" }),
      );
    setTyping(false);
    translated(t);
    output(t.result);
    remember(t.result);
    setManual(false);
    setPieces(t.segments.map((x) => x.choices[0]));
    setSavedPieces(t.segments.map((x) => x.choices[0]));
  }
  const arabic = useRef<HTMLTextAreaElement>(null);
  React.useLayoutEffect(() => {
    const box = arabic.current;
    if (!box) return;
    box.style.height = "auto";
    box.style.height =
      Math.min(box.scrollHeight + 4, window.innerHeight * 0.6) + "px";
  }, [src, tab, user, typing, paired, linked]);
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const expire = () => {
      setUser(undefined);
      history([]);
      stars(false);
      done("");
      more(null);
      reset();
      query("");
      find("");
      setTab(0);
    };
    window.addEventListener("expired", expire);
    api("/me")
      .then(signedIn)
      .catch(() => {})
      .finally(() => setReady(true));
    return () => window.removeEventListener("expired", expire);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = localStorage.theme = dark
      ? "dark"
      : "light";
  }, [dark]);
  useEffect(() => {
    const next = file ? URL.createObjectURL(file) : "";
    preview(next);
    return () => URL.revokeObjectURL(next);
  }, [file]);
  function edit(v: string) {
    select(0);
    setView(undefined);
    setTyping(false);
    setSrc(v);
    clearOutput();
    hints({});
    note("");
  }
  function reset() {
    edit("");
    setResults([]);
    setPdf(undefined);
    setParagraph(false);
    pick(undefined);
    scanned(undefined);
    if (field.current) field.current.value = "";
  }
  async function loadPage(doc: File, n: number) {
    const body = new FormData();
    body.append("file", doc);
    const resp = await fetch("/pdf-page?page=" + n, { method: "POST", body });
    if (resp.status === 401) window.dispatchEvent(new Event("expired"));
    if (!resp.ok) throw Error((await resp.json()).detail);
    const f = new File([await resp.blob()], "page.jpg", { type: "image/jpeg" });
    if (f.size > 8000000) throw Error("Страница превышает 8 МБ");
    upload(f);
    setPdf({
      file: doc,
      page: n,
      count: Number(resp.headers.get("X-Page-Count")),
    });
  }
  async function word() {
    const resp = await fetch("/docx", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: src, result: out }),
    });
    if (resp.status === 401) window.dispatchEvent(new Event("expired"));
    if (!resp.ok) throw Error("Не удалось создать DOCX");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await resp.blob());
    a.download = "ArabicVision.docx";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  function upload(f?: File) {
    if (!f) return;
    if (f.type === "application/pdf" || /\.pdf$/i.test(f.name)) {
      if (f.size > 8000000) {
        note("Максимум 8 МБ");
        return;
      }
      run("Открываем PDF", () => loadPage(f, 1));
      return;
    }
    if (
      f.size > 8000000 ||
      !["image/png", "image/webp", "image/jpeg"].includes(f.type)
    ) {
      note("Выберите PDF, PNG, JPG или WebP до 8 МБ");
      return;
    }
    setResults([]);
    setPdf(undefined);
    if (scan && scan.text === src && !out) edit("");
    pick(f);
    scanned(undefined);
    note("");
  }
  async function run(label: string, fn: () => Promise<void>) {
    if (busy) return;
    setBusy(label);
    note("");
    try {
      await fn();
    } catch (e) {
      note(
        e instanceof TypeError
          ? "Сервер недоступен. Проверьте подключение и повторите попытку."
          : (e as Error).message,
      );
    } finally {
      setBusy("");
    }
  }
  async function compare() {
    if (!file) return;
    setResults([]);
    for (const [id, label] of [
      ["auto", "Базовая"],
      ...(versions.includes("V1") ? [["auto-trained", "PaddleOCR · V1"]] : []),
      ...(versions.includes("V2") ? [["auto-adapt", "PaddleOCR · V2"]] : []),
      ...(versions.includes("V3") ? [["auto-v3", "PaddleOCR · V3"]] : []),
      ...(versions.length ? [["auto-hybrid", "Гибрид"]] : []),
      ["block", "Tesseract"],
    ]) {
      setBusy("Сравниваем модели · " + label);
      const body = new FormData();
      body.append("file", file);
      try {
        const result: Scan = await api(
          "/ocr?mode=" + id + "&clean=" + clean + "&body_only=" + bodyOnly,
          body,
        );
        setResults((prev) => [...prev, { id, label, result }]);
      } catch (e) {
        setResults((prev) => [
          ...prev,
          { id, label, error: (e as Error).message },
        ]);
      }
    }
  }
  async function read() {
    if (!file) return;
    if (
      translation &&
      saved !== out &&
      !window.confirm("Заменить текст и потерять несохранённые правки?")
    )
      return;
    if (mode.startsWith("line")) {
      const img = new Image();
      img.src = url;
      await img.decode();
      if (
        img.naturalWidth < 2 * img.naturalHeight &&
        !window.confirm(
          "На фото может быть несколько строк. Для страницы лучше выбрать «Авто». Продолжить в режиме одной строки?",
        )
      )
        return;
    }
    const body = new FormData();
    body.append("file", file);
    const r: Scan = await api(
      "/ocr?mode=" + mode + "&clean=" + clean + "&body_only=" + bodyOnly,
      body,
    );
    scanned(r);
    edit(r.text);
    select(
      Math.max(
        0,
        r.lines.findIndex((l) => l.review),
      ),
    );
    if (window.innerWidth <= 740)
      requestAnimationFrame(() =>
        document
          .querySelector(".inputpanel")
          ?.scrollIntoView({ block: "start" }),
      );
  }
  async function lookup() {
    const text = tab === 1 ? q : src;
    const res = await api("/search", { text });
    hints(res);
    if (!Object.keys(res).length) note("Подходящих слов не найдено");
  }
  function save() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([src + "\n\n" + out], { type: "text/plain;charset=utf-8" }),
    );
    a.download = "ArabicVision.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  const suggestions = Object.entries(items).flatMap(([key, itemsForWord]) =>
    [false, true].map((spacing) => {
      const list = itemsForWord.filter(
        (item) => item.word.includes(" ") === spacing,
      );
      if (!list.length) return null;
      return (
        <div className="matches" key={key + String(spacing)}>
          <span>{spacing ? "Восстановить пробел" : "Поиск по словарю"}</span>
          <b dir="rtl">{key}</b>
          {list.map((x) => (
            <button
              key={x.word}
              type="button"
              onClick={() => {
                if (!discard()) return;
                if (tab === 1) {
                  reset();
                  edit(x.word);
                  setTab(0);
                } else
                  edit(
                    src.replace(/[ء-غف-ْپچگکھیـ]+/gu, (w) =>
                      w === key ? x.word : w,
                    ),
                  );
              }}
            >
              <strong dir="rtl">{x.word}</strong>
              {x.ru && " · " + x.ru}
              <small>
                {spacing
                  ? "Минимум по двум словам"
                  : x.edits
                    ? "Правок " +
                      x.edits +
                      " · сходство " +
                      Math.round(x.similarity * 100) +
                      "%"
                    : "Точное совпадение"}{" "}
                · Zipf {x.frequency}
              </small>
            </button>
          ))}
        </div>
      );
    }),
  );
  const themeSwitch = (
    <button
      type="button"
      className="round"
      aria-label="Сменить тему"
      onClick={() => setDark(!dark)}
    >
      {dark ? <Sun /> : <Moon />}
    </button>
  );
  if (!ready)
    return (
      <div className="loading">
        <Brand />
      </div>
    );
  return (
    <div
      className={user ? "workspace" + (tab === 3 ? " metrics" : "") : "auth"}
    >
      {user && view && (
        <Workspace
          view={view}
          close={() => setView(undefined)}
          src={src}
          out={out}
          scan={scan}
          url={url}
          name={pdf?.file.name || file?.name || "Документ"}
          index={validIndex}
          select={select}
          paired={paired}
          save={save}
          alternatives={
            translation?.segments.length === src.split("\n").length
              ? translation.segments.map((x) => x.choices)
              : []
          }
          change={(v) => {
            output(v);
            setManual(false);
            if (translation?.segments.length === v.split("\n").length)
              setPieces(v.split("\n"));
          }}
          correct={(r) => {
            if (r.text !== src) {
              if (!discard()) return false;
              edit(r.text);
              select(validIndex);
            }
            scanned(r);
            return true;
          }}
        />
      )}
      {user && (
        <header>
          <div className="wrap bar">
            <Brand />
            {user && (
              <nav>
                {tabs.map((t, i) => (
                  <button
                    disabled={!!busy}
                    key={t}
                    aria-current={tab === i ? "page" : undefined}
                    className={tab === i ? "current" : ""}
                    onClick={() => {
                      note("");
                      hints({});
                      setTab(i);
                      if (i === 2)
                        run("Загружаем историю", async () =>
                          loadHistory(filter, favorites),
                        );
                    }}
                  >
                    {React.createElement(controls[i])}
                    {t}
                  </button>
                ))}
              </nav>
            )}
            <div className="account">
              {themeSwitch}
              <span className="username" title={user.login}>
                {user.login}
              </span>
              <button
                className="round"
                aria-label="Выйти"
                title="Выйти"
                disabled={!!busy}
                onClick={() => {
                  if (
                    !translation ||
                    saved === out ||
                    window.confirm("Выйти без сохранения правок?")
                  )
                    run("Выходим", async () => {
                      await api("/logout", {});
                      window.dispatchEvent(new Event("expired"));
                      setReg(false);
                      show(false);
                    });
                }}
              >
                <LogOut />
              </button>
            </div>
          </div>
        </header>
      )}
      <main className="wrap">
        {busy && <div role="status">{busy}…</div>}
        {msg && (
          <div role="alert">
            {msg}
            <button
              className="round"
              onClick={() => note("")}
              aria-label="Закрыть"
            >
              <X />
            </button>
          </div>
        )}
        <fieldset disabled={!!busy}>
          {!user ? (
            <div className="entry">
              <section className="poster">
                <Brand />
                <div className="caption">
                  <div className="kicker">
                    <Sparkle />
                    Переводчик с распознаванием текста
                  </div>
                  <h1>
                    С арабского
                    <br />
                    на русский
                  </h1>
                  <p>
                    Переводите печатный текст с фотографий, сканов и страниц
                    PDF.
                  </p>
                </div>
              </section>
              <div className="login">
                {themeSwitch}
                <form
                  className="authform"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const body = Object.fromEntries(
                      new FormData(e.currentTarget),
                    );
                    run("Проверяем данные", async () => {
                      try {
                        await api("/account/" + (reg ? "register" : "login"), body);
                      } catch (e) {
                        if (!reg && e instanceof Error && e.name === "PasswordChange")
                          setChangePassword(true);
                        throw e;
                      }
                      signedIn(await api("/me"));
                    });
                  }}
                >
                  <Seal />
                  <h2>{reg ? "Регистрация" : "Добро пожаловать"}</h2>
                  <p>
                    {reg
                      ? "Создайте аккаунт, чтобы сохранять переводы."
                      : "Войдите в ArabicVision, чтобы начать перевод."}
                  </p>
                  <label>
                    Логин
                    <input
                      placeholder={
                        reg ? "От 3 латинских букв или цифр" : "Ваш логин"
                      }
                      name="login"
                      autoComplete="username"
                      required
                      pattern="[a-zA-Z0-9_.\-]{3,48}"
                      title="От 3 до 48 знаков латиницей, цифры, точка, дефис или подчёркивание"
                    />
                  </label>
                  <label>
                    Пароль
                    <span className="password">
                      <input
                        name="password"
                        autoComplete={reg ? "new-password" : "current-password"}
                        type={visible ? "text" : "password"}
                        placeholder={reg ? "Уникальная фраза от 15 символов" : "Текущий пароль"}
                        required
                        minLength={reg ? 15 : 8}
                        maxLength={128}
                      />
                      <button
                        className="round"
                        type="button"
                        aria-label={
                          visible ? "Скрыть пароль" : "Показать пароль"
                        }
                        onClick={() => show(!visible)}
                      >
                        {visible ? <EyeOff /> : <Eye />}
                      </button>
                    </span>
                  </label>
                  {!reg && (
                    <label>
                      <input type="checkbox" checked={changePassword}
                        onChange={e => setChangePassword(e.currentTarget.checked)} />
                      Сменить пароль при входе
                    </label>
                  )}
                  {!reg && changePassword && (
                    <label>
                      Новый пароль
                      <input name="new_password" type="password" autoComplete="new-password"
                        placeholder="Уникальная фраза от 15 символов" required
                        minLength={15} maxLength={128} />
                    </label>
                  )}
                  <button className="primary">
                    {reg ? "Создать аккаунт" : "Войти"} <ArrowRight />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setChangePassword(false);
                      setReg(!reg);
                      show(false);
                      note("");
                    }}
                  >
                    {reg ? "Уже есть аккаунт" : "Зарегистрироваться"}
                  </button>
                </form>
              </div>
            </div>
          ) : tab === 0 ? (
            <>
              <section className="panorama">
                <div className="kicker">
                  <Sparkle />
                  ArabicVision
                </div>
                <h1>С арабского на русский</h1>
                <p>
                  {paired
                    ? "Выберите строку, чтобы сверить перевод с оригиналом."
                    : linked
                      ? "Проверьте распознанный текст перед переводом."
                      : "Загрузите документ или введите текст вручную."}
                </p>
              </section>
              <div className="actions">
                <span>Перевод</span>
                {linked && (
                  <button className="launch" onClick={() => setView("studio")}>
                    <ScanLine />
                    Студия OCR{" "}
                    {scan.lines.some((l) => l.review) && (
                      <b>{scan.lines.filter((l) => l.review).length}</b>
                    )}
                  </button>
                )}
                {out.trim() && (
                  <button
                    className="readBook"
                    onClick={() => setView("reader")}
                  >
                    <BookOpen />
                    Читать
                  </button>
                )}
                <button
                  className="plain"
                  disabled={!src && !file && !out}
                  onClick={() => {
                    if (discard()) reset();
                  }}
                >
                  <Trash2 />
                  Очистить всё
                </button>
              </div>
              <div className="grid">
                <section className="card upload">
                  <h3>
                    <ScanLine />
                    Документ
                  </h3>
                  <input
                    hidden
                    ref={field}
                    type="file"
                    accept="image/png,image/jpeg,image/webp,application/pdf"
                    onChange={(e) => {
                      upload(e.target.files?.[0]);
                      e.target.value = "";
                    }}
                  />
                  {linked && url ? (
                    <div
                      className="scanPreview"
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => {
                        e.preventDefault();
                        if (!busy) upload(e.dataTransfer.files[0]);
                      }}
                    >
                      <DocumentImage
                        url={url}
                        scan={scan}
                        index={validIndex}
                        onSelect={select}
                      />
                      <button
                        className="plain"
                        onClick={() => field.current?.click()}
                      >
                        <ImageUp />
                        Заменить файл
                      </button>
                    </div>
                  ) : (
                    <button
                      className="drop"
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => {
                        e.preventDefault();
                        if (!busy) upload(e.dataTransfer.files[0]);
                      }}
                      onClick={() => field.current?.click()}
                    >
                      {url ? (
                        <span className="preview">
                          <img src={url} alt="Загруженное изображение" />
                        </span>
                      ) : (
                        <>
                          <ImageUp />
                          <strong>Загрузить файл</strong>
                          <span>или перетащить сюда</span>
                          <small>PDF, JPG, PNG, WebP · до 8 МБ</small>
                        </>
                      )}
                    </button>
                  )}
                  {pdf && (
                    <div className="row">
                      <button
                        disabled={pdf.page <= 1}
                        onClick={() =>
                          run("Открываем PDF", () =>
                            loadPage(pdf.file, pdf.page - 1),
                          )
                        }
                      >
                        ←
                      </button>
                      <span>
                        Страница {pdf.page} из {pdf.count}
                      </span>
                      <button
                        disabled={pdf.page >= pdf.count}
                        onClick={() =>
                          run("Открываем PDF", () =>
                            loadPage(pdf.file, pdf.page + 1),
                          )
                        }
                      >
                        →
                      </button>
                      <small>
                        Нажмите «Распознать», чтобы заменить текст выбранной
                        страницей.
                      </small>
                    </div>
                  )}
                  <button
                    className="example"
                    onClick={() =>
                      run("Загружаем пример", async () => {
                        const resp = await fetch("/page.png");
                        if (!resp.ok) throw Error("Пример недоступен");
                        upload(
                          new File([await resp.blob()], "page.png", {
                            type: "image/png",
                          }),
                        );
                      })
                    }
                  >
                    <Images />
                    Попробовать на примере
                  </button>
                  <div className="step">Режим распознавания</div>
                  <select
                    aria-label="Режим OCR"
                    value={mode}
                    onChange={(e) => {
                      choose(e.target.value);
                      scanned(undefined);
                    }}
                  >
                    {versions.length > 0 && (
                      <option value="auto-hybrid">Гибрид · страница</option>
                    )}
                    {versions.length > 0 && (
                      <option value="line-hybrid">Гибрид · одна строка</option>
                    )}
                    {versions.includes("V3") && (
                      <option value="auto-v3">Авто · V3</option>
                    )}
                    {versions.includes("V3") && (
                      <option value="line-v3">Одна строка · V3</option>
                    )}
                    <option value="auto">Авто · базовая</option>
                    {versions.includes("V1") && (
                      <option value="auto-trained">Авто · V1</option>
                    )}
                    {versions.includes("V2") && (
                      <option value="auto-adapt">Авто · V2</option>
                    )}
                    {versions.includes("V2") && (
                      <option value="line-adapt">Одна строка · V2</option>
                    )}
                    {versions.includes("V1") && (
                      <option value="line-trained">Одна строка · V1</option>
                    )}
                    <option value="line">Одна строка · базовая</option>
                    <option value="block">Скан книги · Tesseract</option>
                  </select>
                  <details className="options">
                    <summary>
                      <SlidersHorizontal />
                      Настройки OCR
                      <ChevronDown />
                    </summary>
                    <small>
                      {mode.startsWith("line")
                        ? "Обрежьте фото до одной строки. Для нескольких строк выберите «Авто»."
                        : mode === "block"
                          ? "Для плотного текста книги. На отдельных надписях возможны пропуски."
                          : "Для книжных страниц попробуйте Tesseract."}
                    </small>
                    <label>
                      <input
                        type="checkbox"
                        checked={clean}
                        onChange={(e) => {
                          bw(e.target.checked);
                          setResults([]);
                          scanned(undefined);
                        }}
                      />{" "}
                      Чёрно-белый режим
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={bodyOnly}
                        onChange={(e) => {
                          crop(e.target.checked);
                          scanned(undefined);
                          setResults([]);
                        }}
                      />{" "}
                      Читать до линии сносок
                      <small>
                        Только для страниц. Проверьте, что линия не отделяет
                        основной текст.
                      </small>
                    </label>
                  </details>
                  <button
                    className="secondary"
                    disabled={!file}
                    onClick={() => run("Ищем и распознаём строки", read)}
                  >
                    Распознать
                  </button>
                  <button
                    className="compare"
                    disabled={!file}
                    onClick={() => run("Сравниваем модели", compare)}
                  >
                    Сравнить режимы
                  </button>
                  {scan && (
                    <small>
                      {scan.engine} · {scan.ms} мс{" "}
                      {scan.lines.length > 0
                        ? " · строк " + scan.lines.length
                        : ""}
                    </small>
                  )}
                </section>
                <section className="card inputpanel">
                  <h3>
                    <b lang="ar" aria-hidden="true">
                      ع
                    </b>{" "}
                    Арабский <small>{src.length} / 2000</small>
                  </h3>
                  {(linked || paired) && (
                    <button
                      className="toggleSource"
                      onClick={() => {
                        setTyping(!typing);
                        if (!typing)
                          requestAnimationFrame(() => arabic.current?.focus());
                      }}
                    >
                      {typing ? <Check /> : <PencilLine />}
                      {typing ? "По строкам" : "Редактировать текст"}
                    </button>
                  )}
                  {(linked || paired) && !typing ? (
                    <Rows
                      rtl
                      lines={src.split("\n")}
                      index={validIndex}
                      select={select}
                    />
                  ) : (
                    <textarea
                      aria-label="Арабский текст"
                      ref={arabic}
                      lang="ar"
                      dir="rtl"
                      value={src}
                      maxLength={2000}
                      onChange={(e) => {
                        if (discard()) {
                          edit(e.target.value);
                          setTyping(true);
                        }
                      }}
                      placeholder="اكتب النص هنا"
                    />
                  )}
                  <label className="join">
                    <input
                      type="checkbox"
                      checked={paragraph}
                      onChange={(e) => {
                        if (!discard()) return;
                        setParagraph(e.target.checked);
                        clearOutput();
                      }}
                    />
                    Объединять строки абзаца
                  </label>
                  {src.length > 2000 && (
                    <p>Для перевода оставьте до 2000 символов.</p>
                  )}
                  {suggestions}
                  <div className="buttons">
                    <button
                      className="primary"
                      disabled={!src.trim() || src.length > 2000}
                      onClick={() => run("Переводим текст", getTranslation)}
                    >
                      Перевести <ArrowRight />
                    </button>
                    <button
                      className="plain"
                      disabled={!src.trim() || src.length > 2000}
                      onClick={() => run("Проверяем слова", lookup)}
                    >
                      <BookOpen />
                      Проверить по словарю
                    </button>
                  </div>
                </section>
                <section className="card outputpanel">
                  <h3>
                    <b aria-hidden="true">Я</b>Русский
                    {translation && (
                      <button
                        className="round"
                        title="Редактировать"
                        aria-label="Редактировать перевод"
                        onClick={() => setManual(!manual)}
                      >
                        {manual ? <Check /> : <PencilLine />}
                      </button>
                    )}
                  </h3>
                  {manual ? (
                    <textarea
                      aria-label="Исправленный перевод"
                      value={out}
                      maxLength={10000}
                      onChange={(e) => {
                        output(e.target.value);
                        note("");
                      }}
                    />
                  ) : paired ? (
                    <Rows
                      pairedSource={!typing}
                      lines={out.split("\n")}
                      index={validIndex}
                      select={select}
                    />
                  ) : (
                    <output>
                      {out || <span>Здесь появится перевод</span>}
                    </output>
                  )}
                  {translation && (
                    <>
                      {translation.previous && translation.previous !== out && (
                        <details className="choices memory">
                          <summary>
                            Ваша прошлая правка <ChevronDown />
                          </summary>
                          <p>{translation.previous}</p>
                          <button
                            onClick={() => {
                              if (discard()) {
                                output(translation.previous!);
                                setManual(false);
                              }
                            }}
                          >
                            Использовать правку
                          </button>
                        </details>
                      )}
                      {translation.segments.some(
                        (s) => s.warnings.length > 0,
                      ) && (
                        <p className="warning">
                          {Array.from(
                            new Set(
                              translation.segments.flatMap((s) => s.warnings),
                            ),
                          ).join(". ")}
                          . Проверьте варианты перед сохранением.
                        </p>
                      )}
                      {!manual &&
                        translation.segments.some(
                          (s) => s.choices.length > 1,
                        ) && (
                          <details className="choices">
                            <summary>
                              Варианты перевода <ChevronDown />
                            </summary>
                            {translation.segments.map(
                              (seg, n) =>
                                seg.choices.length > 1 && (
                                  <div key={n}>
                                    <p lang="ar" dir="rtl">
                                      {seg.source}
                                    </p>
                                    {seg.choices.map((v, i) => (
                                      <button
                                        type="button"
                                        key={i}
                                        aria-pressed={pieces[n] === v}
                                        onClick={() => applyVariant(n, v)}
                                      >
                                        {v}
                                      </button>
                                    ))}
                                  </div>
                                ),
                            )}
                          </details>
                        )}
                      {saved !== out && (
                        <div className="row save">
                          <button
                            className="primary"
                            disabled={!out.trim()}
                            onClick={() =>
                              run("Сохраняем", async () => {
                                await api(
                                  "/history/" + translation.id + "/revision",
                                  { result: out },
                                );
                                remember(out);
                                setSavedPieces(pieces);
                                setManual(false);
                                note("Сохранено в истории");
                              })
                            }
                          >
                            Сохранить в истории
                          </button>
                          <button
                            aria-label="Отменить правки"
                            title="Отменить правки"
                            onClick={() => {
                              output(saved);
                              setPieces(savedPieces);
                              setManual(false);
                            }}
                          >
                            <RotateCcw />
                          </button>
                        </div>
                      )}
                    </>
                  )}
                  <div className="row downloads">
                    <button
                      disabled={!out}
                      onClick={() =>
                        run("Копируем", async () => {
                          await navigator.clipboard.writeText(out);
                          note("Скопировано");
                        })
                      }
                    >
                      <Copy />
                      Копировать
                    </button>
                    <details
                      key={out ? "available" : "empty"}
                      onKeyDown={(e) => {
                        if (e.key === "Escape") e.currentTarget.open = false;
                      }}
                      onBlur={(e) => {
                        if (!e.currentTarget.contains(e.relatedTarget))
                          e.currentTarget.open = false;
                      }}
                    >
                      <summary
                        aria-disabled={!out}
                        onClick={(e) => {
                          if (!out || busy) e.preventDefault();
                        }}
                      >
                        <Download />
                        Скачать
                        <ChevronDown />
                      </summary>
                      <div>
                        <button disabled={!out} onClick={save}>
                          <FileText />
                          Текст · TXT
                        </button>
                        <button
                          disabled={!out}
                          onClick={() => run("Создаём DOCX", word)}
                        >
                          <FileText />
                          Word · DOCX
                        </button>
                        <button disabled={!out} onClick={() => window.print()}>
                          <Printer />
                          Печать / PDF
                        </button>
                      </div>
                    </details>
                    <div className="printonly">
                      <h2>ArabicVision</h2>
                      <p dir="rtl" lang="ar">
                        {src}
                      </p>
                      <hr />
                      <p>{out}</p>
                    </div>
                  </div>
                </section>
              </div>
              {results.length > 0 && (
                <section className="comparisons">
                  <h2>Сравнение на одном изображении</h2>
                  <p>
                    Выберите текст для перевода. Он заменит содержимое поля
                    «Арабский».
                  </p>
                  <div className="resultgrid">
                    {results.map(({ id, label, result, error }) => (
                      <article className="card" key={id}>
                        <h3>{label}</h3>
                        {result ? (
                          <>
                            <small>
                              {result.engine} · {result.ms} мс
                            </small>
                            <div className="ocrtext" dir="rtl" lang="ar">
                              {result.text}
                            </div>
                            <button
                              className="secondary"
                              onClick={() => {
                                if (!discard()) return;
                                choose(id);
                                scanned(result);
                                edit(result.text);
                                document
                                  .querySelector(".inputpanel")
                                  ?.scrollIntoView({ block: "start" });
                              }}
                            >
                              Выбрать текст
                            </button>
                          </>
                        ) : (
                          <p>{error}</p>
                        )}
                      </article>
                    ))}
                  </div>
                  <button onClick={() => setResults([])}>
                    Закрыть сравнение
                  </button>
                </section>
              )}
            </>
          ) : tab === 1 ? (
            <>
              <section className="panorama sub">
                <div className="kicker">
                  <BookOpen />
                  ArabicVision
                </div>
                <h1>Словарь</h1>
              </section>
              <section className="card lexicon">
                <h3>Поиск по словарю</h3>
                <p>
                  {user.words.toLocaleString("ru")} словоформ{" "}
                  {user.definitions
                    ? " · С русским значением — " + user.definitions
                    : ""}
                  . Нажмите на слово, чтобы открыть его в переводчике.
                </p>
                <form
                  className="row"
                  onSubmit={(e) => {
                    e.preventDefault();
                    run("Подбираем варианты", lookup);
                  }}
                >
                  <input
                    aria-label="Поиск по словарю"
                    lang="ar"
                    dir="rtl"
                    placeholder="كتتب"
                    maxLength={64}
                    required
                    value={q}
                    onChange={(e) => {
                      query(e.target.value);
                      hints({});
                    }}
                  />
                  <button className="primary">
                    <Search />
                    Найти
                  </button>
                </form>
                <div className="examples">
                  <small>Попробуйте</small>
                  {[
                    ["كتتب", "Опечатка"],
                    ["مدسرة", "Перестановка"],
                    ["كتابمدرسة", "Пропущен пробел"],
                  ].map(([word, title]) => (
                    <button
                      key={word}
                      onClick={() => {
                        query(word);
                        hints({});
                        run("Проверяем слово", async () =>
                          hints(await api("/search", { text: word })),
                        );
                      }}
                    >
                      {title}
                      <bdi dir="rtl">{word}</bdi>
                    </button>
                  ))}
                </div>
                {suggestions}
                <p>
                  Сходство показывает долю общих триграмм. Чем выше Zipf, тем
                  чаще встречается слово.
                </p>
              </section>
            </>
          ) : tab === 3 ? (
            <Analytics words={user.words} />
          ) : (
            <>
              <section className="panorama sub">
                <div className="kicker">
                  <History />
                  ArabicVision
                </div>
                <h1>История</h1>
              </section>
              <div className="archive">
                <form
                  className="archiveSearch"
                  onSubmit={(e) => {
                    e.preventDefault();
                    run("Ищем переводы", () => loadHistory(filter, favorites));
                  }}
                >
                  <input
                    type="search"
                    dir="auto"
                    aria-label="Поиск по истории"
                    placeholder="Поиск по оригиналу и переводу"
                    maxLength={200}
                    value={filter}
                    onChange={(e) => find(e.target.value)}
                  />
                  <button className="primary">
                    <Search />
                    Найти
                  </button>
                  <button
                    type="button"
                    aria-pressed={favorites}
                    onClick={() =>
                      run("Загружаем историю", () =>
                        loadHistory(filter, !favorites),
                      )
                    }
                  >
                    <Star />
                    Избранное
                  </button>
                </form>
                {searched && (
                  <button
                    className="plain"
                    onClick={() => {
                      find("");
                      run("Загружаем историю", () =>
                        loadHistory("", favorites),
                      );
                    }}
                  >
                    Сбросить поиск «{searched}» <X />
                  </button>
                )}
                {!past.length && !busy && (
                  <p>
                    {searched
                      ? "Совпадений нет."
                      : favorites
                        ? "Отметьте перевод звёздочкой, чтобы добавить его в избранное."
                        : "Здесь появятся ваши переводы."}
                  </p>
                )}
                {past.map((item) => (
                  <section className="card history" key={item.id}>
                    <div className="archiveTop">
                      <time dateTime={item.created}>
                        {new Date(item.created).toLocaleString("ru-RU", {
                          dateStyle: "medium",
                          timeStyle: "short",
                        })}
                      </time>
                      <button
                        className="round"
                        aria-label={
                          item.favorite
                            ? "Убрать из избранного"
                            : "Добавить в избранное"
                        }
                        aria-pressed={item.favorite}
                        onClick={() =>
                          run("Обновляем избранное", () => favorite(item))
                        }
                      >
                        <Star />
                      </button>
                      <button
                        className="round remove"
                        aria-label="Удалить перевод"
                        onClick={() =>
                          run("Удаляем перевод", () => removeEntry(item))
                        }
                      >
                        <Trash2 />
                      </button>
                    </div>
                    <div className="parallel">
                      <div lang="ar" dir="rtl">
                        {item.source}
                      </div>
                      <p>{item.result}</p>
                    </div>
                    <button
                      className="plain"
                      onClick={() => {
                        if (!discard()) return;
                        reset();
                        edit(item.source);
                        output(item.result);
                        remember(item.result);
                        setParagraph(item.paragraph);
                        translated({
                          id: item.id,
                          result: item.result,
                          segments: [],
                        });
                        setSavedPieces([]);
                        setTab(0);
                        window.scrollTo(0, 0);
                      }}
                    >
                      Открыть в переводчике
                      <ArrowRight />
                    </button>
                  </section>
                ))}
                {cursor && (
                  <button
                    className="older"
                    onClick={() =>
                      run("Загружаем историю", () =>
                        loadHistory(searched, favorites, cursor),
                      )
                    }
                  >
                    Показать ещё <ChevronDown />
                  </button>
                )}
              </div>
            </>
          )}
        </fieldset>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
