import React, { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Download,
  Minus,
  Plus,
  ScanLine,
  Type,
  Check,
} from "lucide-react";
import { Brand, Seal } from "./identity";
import type { Scan } from "./main";

const label = (i: number) => String(i + 1).padStart(2, "0");

export function DocumentImage({
  url,
  scan,
  index,
  onSelect,
}: {
  url: string;
  scan: Scan;
  index: number;
  onSelect: (i: number) => void;
}) {
  return (
    <span className="preview sheet">
      <img src={url} alt="Загруженное изображение" />
      {scan.lines.map(({ box: [x, y, r, d], review }, i) => (
        <button
          type="button"
          key={i}
          aria-label={"Область строки " + (i + 1)}
          aria-pressed={i === index}
          className={"box" + (review ? " unsure" : "")}
          onClick={() => onSelect(i)}
          style={{
            left: (x / scan.width) * 100 + "%",
            top: (y / scan.height) * 100 + "%",
            width: ((r - x) / scan.width) * 100 + "%",
            height: ((d - y) / scan.height) * 100 + "%",
          }}
        />
      ))}
    </span>
  );
}

export function Rows({
  lines,
  index,
  select,
  rtl = false,
  pairedSource = true,
}: {
  lines: string[];
  index: number;
  select: (n: number) => void;
  rtl?: boolean;
  pairedSource?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  // Match wrapped rows only while the two panels sit side by side.
  React.useLayoutEffect(() => {
    if (rtl || !ref.current) return;
    const right = ref.current;
    const left = right.closest(".grid")?.querySelector<HTMLElement>(".inputpanel .syncRows");
    if (!left || left.childElementCount !== right.childElementCount) return;
    const columns = window.matchMedia("(min-width: 1101px)");
    const pairs = Array.from(right.children, (button, i) => [
      left.children[i] as HTMLElement, button as HTMLElement,
    ]);
    const clear = () => pairs.forEach(pair =>
      pair.forEach(el => el.style.removeProperty("--row-height")));
    const align = () => {
      if (!columns.matches) return clear();
      const heights = pairs.map(pair => Math.max(56, ...pair.map(el =>
        (el.lastElementChild as HTMLElement).offsetHeight + 12)));
      pairs.forEach((pair, i) => pair.forEach(el =>
        el.style.setProperty("--row-height", heights[i] + "px")));
    };
    const observer = new ResizeObserver(align);
    pairs.forEach(pair => pair.forEach(el => observer.observe(el.lastElementChild!)));
    const fromLeft = () => { if (columns.matches) right.scrollTop = left.scrollTop; };
    const fromRight = () => { if (columns.matches) left.scrollTop = right.scrollTop; };
    left.addEventListener("scroll", fromLeft);
    right.addEventListener("scroll", fromRight);
    columns.addEventListener("change", align);
    align();
    return () => {
      observer.disconnect();
      columns.removeEventListener("change", align);
      left.removeEventListener("scroll", fromLeft);
      right.removeEventListener("scroll", fromRight);
      clear();
    };
  }, [rtl, lines.length, pairedSource]);
  useEffect(() => {
    const parent = ref.current,
      el = parent?.children[index] as HTMLElement;
    if (
      parent &&
      el &&
      (el.offsetTop < parent.scrollTop ||
        el.offsetTop + el.offsetHeight > parent.scrollTop + parent.clientHeight)
    )
      parent.scrollTop =
        el.offsetTop - (parent.clientHeight - el.offsetHeight) / 2;
  }, [index]);
  return (
    <div ref={ref} className="syncRows">
      {lines.map((s, i) => (
        <button
          type="button"
          key={i}
          aria-pressed={i === index}
          onClick={() => select(i)}
        >
          <small>{label(i)}</small>
          <span lang={rtl ? "ar" : "ru"} dir={rtl ? "rtl" : "ltr"}>
            {s}
          </span>
        </button>
      ))}
    </div>
  );
}

type Props = {
  view: "studio" | "reader";
  close: () => void;
  src: string;
  out: string;
  scan?: Scan;
  url: string;
  name: string;
  index: number;
  select: (n: number) => void;
  paired: boolean;
  save: () => void;
  correct: (s: Scan) => boolean;
  change: (s: string) => void;
  alternatives: string[][];
};
export default function Workspace({
  view,
  close,
  src,
  out,
  scan,
  url,
  name,
  index,
  select,
  paired,
  save,
  correct,
  change,
  alternatives,
}: Props) {
  const modal = useRef<HTMLDialogElement>(null);
  const [zoom, setZoom] = useState(100),
    [font, size] = useState(22);
  const [draft, setDraft] = useState(scan?.lines || []);
  const studio = view === "studio";
  const initialTranslation = useRef(out);
  const original = src.split("\n"),
    russian = out.split("\n");
  const row = draft[index];
  const dirty = studio && draft !== scan?.lines;
  const changed = studio && draft.some((l, i) => l.text !== original[i]);
  const update = (text: string, source = "Вручную") =>
    setDraft(
      draft.map((l, i) =>
        i === index ? { ...l, text, source, review: false } : l,
      ),
    );
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const exit = () => {
    if (!dirty || window.confirm("Выйти без применения изменений OCR?"))
      close();
  };
  useEffect(() => {
    const el = modal.current!;
    el.showModal();
    return () => el.close();
  }, []);
  useEffect(() => {
    if (studio) {
      const box = modal.current?.querySelector(
        ".box[aria-pressed=true]",
      ) as HTMLElement;
      const canvas = modal.current?.querySelector(".lightbox");
      if (canvas && box) {
        const a = canvas.getBoundingClientRect(),
          b = box.getBoundingClientRect();
        canvas.scrollBy(
          b.left + b.width / 2 - a.left - a.width / 2,
          b.top + b.height / 2 - a.top - a.height / 2,
        );
      }
    } else
      modal.current
        ?.querySelector(".pair[aria-pressed=true]")
        ?.scrollIntoView({ block: "nearest" });
  }, [index, zoom, studio]);
  return (
    <dialog
      ref={modal}
      aria-label={studio ? "Студия OCR" : "Читальный зал"}
      className={"focusView " + view}
      onCancel={(e) => {
        e.preventDefault();
        exit();
      }}
    >
      <div className="focusBar">
        <button className="back" onClick={exit}>
          <ArrowLeft />К переводу
        </button>
        <Brand />
        <div className="tools">
          {!studio && (
            <>
              <button
                aria-label="Уменьшить шрифт"
                disabled={font <= 16}
                onClick={() => size(font - 2)}
              >
                <Minus />
              </button>
              <Type />
              <button
                aria-label="Увеличить шрифт"
                disabled={font >= 34}
                onClick={() => size(font + 2)}
              >
                <Plus />
              </button>
            </>
          )}
          {!studio && (
            <button className="solid" onClick={save}>
              <Download /> TXT
            </button>
          )}
          {studio && (
            <button
              className="solid"
              disabled={(!dirty && initialTranslation.current === out) || draft.some((l) => !l.text.trim())}
              onClick={() => {
                if (
                  scan &&
                  correct({
                    ...scan,
                    lines: draft,
                    text: draft.map((l) => l.text).join("\n"),
                  })
                )
                  close();
              }}
            >
              <Check />
              Применить
            </button>
          )}
        </div>
      </div>
      {studio && scan && row ? (
        <div className="bench">
          <div className="scanArea">
            <div className="tools">
              <ScanLine />
              <span className="filename">{name}</span>
              <button
                aria-label="Уменьшить"
                disabled={zoom <= 100}
                onClick={() => setZoom(zoom - 25)}
              >
                <Minus />
              </button>
              <button title="По ширине" onClick={() => setZoom(100)}>
                {zoom}%
              </button>
              <button
                aria-label="Увеличить"
                disabled={zoom >= 350}
                onClick={() => setZoom(zoom + 25)}
              >
                <Plus />
              </button>
            </div>
            <div className="lightbox">
              <div style={{ width: zoom + "%" }}>
                <DocumentImage
                  url={url}
                  scan={{ ...scan, lines: draft }}
                  index={index}
                  onSelect={select}
                />
              </div>
            </div>
            <div className="scanInfo">
              {scan.engine} · {scan.ms} мс · {scan.width} × {scan.height} px
            </div>
          </div>
          <div className="proof" key={index}>
            <h2>
              Проверка строк{" "}
              <small>
                {index + 1} / {draft.length}
              </small>
            </h2>
            <div className="strip">
              {draft.map((l, i) => (
                <button
                  key={i}
                  className={l.review ? "unsure" : ""}
                  aria-pressed={index === i}
                  onClick={() => select(i)}
                >
                  {label(i)}
                </button>
              ))}
            </div>
            <label>
              Арабский текст
              <input
                lang="ar"
                dir="rtl"
                value={row.text}
                onChange={(e) => update(e.target.value)}
              />
            </label>
            {row.review && (
              <button onClick={() => update(row.text, row.source)}>
                Подтвердить строку <Check />
              </button>
            )}
            {!!row.choices?.length && (
              <div className="picks">
                <small>Варианты распознавания</small>
                {row.choices.map((c) => (
                  <button
                    key={c.source}
                    aria-pressed={
                      row.source === c.source && row.text === c.text
                    }
                    onClick={() => update(c.text, c.source)}
                  >
                    {c.source}
                    <bdi lang="ar" dir="rtl">
                      {c.text}
                    </bdi>
                  </button>
                ))}
              </div>
            )}
            {changed ? (
              <p>После применения переведите исправленный текст заново.</p>
            ) : paired ? (
              <>
                <label>
                  Русский перевод
                  <textarea
                    value={russian[index]}
                    rows={3}
                    maxLength={Math.max(
                      0,
                      10000 - out.length + russian[index].length,
                    )}
                    onChange={(e) =>
                      change(
                        russian
                          .map((s, i) =>
                            i === index
                              ? e.target.value.replace(/\n/g, " ")
                              : s,
                          )
                          .join("\n"),
                      )
                    }
                  />
                </label>
                {alternatives[index]?.length > 1 && (
                  <div className="picks">
                    <small>Варианты перевода</small>
                    {alternatives[index].map((s, i) => (
                      <button
                        key={i}
                        aria-pressed={russian[index] === s}
                        onClick={() =>
                          change(
                            russian
                              .map((v, j) => (j === index ? s : v))
                              .join("\n"),
                          )
                        }
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                )}
                <small>
                  Правки перевода появятся в редакторе. Там их можно сохранить в
                  истории.
                </small>
              </>
            ) : (
              <p>
                Проверьте текст по изображению. Для построчного перевода
                отключите объединение строк в редакторе и нажмите «Перевести».
              </p>
            )}
            <div className="stepper">
              <button disabled={!index} onClick={() => select(index - 1)}>
                <ArrowLeft />
                Назад
              </button>
              {index + 1 < draft.length ? (
                <button className="solid" onClick={() => select(index + 1)}>
                  Следующая строка <ArrowRight />
                </button>
              ) : (
                !dirty && (
                  <button className="solid" onClick={exit}>
                    Готово <Check />
                  </button>
                )
              )}
            </div>
          </div>
        </div>
      ) : (
        <article className="spread" style={{ fontSize: font }}>
          <Seal />
          <h2>Параллельное чтение</h2>
          <div className="bookTitles">
            <span>Перевод</span>
            <span>Оригинал</span>
          </div>
          {paired ? (
            original.map((s, i) => (
              <button
                key={i}
                className="pair"
                aria-pressed={i === index}
                onClick={() => select(i)}
              >
                <span>{russian[i]}</span>
                <b>{label(i)}</b>
                <span dir="rtl" lang="ar">
                  {s}
                </span>
              </button>
            ))
          ) : (
            <div className="pair whole">
              <span>{out}</span>
              <span dir="rtl" lang="ar">
                {src}
              </span>
            </div>
          )}
          <Seal />
        </article>
      )}
    </dialog>
  );
}
