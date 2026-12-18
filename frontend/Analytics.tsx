import hybridRun from "./hybrid.json";
import React, { useState } from "react";
import { measurements } from "./measurements";

const methods = {
  bounded: "Комбинированный · новый",
  hybrid: "Комбинированный · прежний",
  edit: "Левенштейн",
  trigram: "Триграммы",
  exact: "Точное совпадение",
};
const groups = {
  total: "Все ошибки",
  delete: "Пропуск буквы",
  insert: "Лишняя буква",
  replace: "Замена буквы",
  swap: "Перестановка",
};
// Independent, fixed experiment from docs/coursework/edges.csv.
const edges = [
  { title: "Все изменения", n: 400, exact: 49, first: 313, top: 347 },
  { title: "Вставка в начале", n: 100, exact: 0, first: 96, top: 100 },
  { title: "Вставка в конце", n: 100, exact: 1, first: 99, top: 99 },
  { title: "Удаление в начале", n: 100, exact: 25, first: 52, top: 72 },
  { title: "Удаление в конце", n: 100, exact: 23, first: 66, top: 76 },
];

function EdgeStudy() {
  const [index, setIndex] = useState(0);
  const row = edges[index];
  const outcomes = [
    ["Первое место", row.first, "#118874"],
    ["Второе или третье место", row.top - row.first, "#758ca2"],
    ["Совпадение с другим словом", row.exact, "#c38530"],
    ["Прочие пропуски", row.n - row.top - row.exact, "#a54b51"],
  ] as const;
  return (
    <section className="card" style={{ marginTop: 20 }}>
      <h3>Ошибки на краях слова</h3>
      <p>В отдельном опыте к 100 словам добавляли букву ت или удаляли одну букву. Каждое слово проверили с обоих концов.</p>
      <select aria-label="Изменение на краю слова" value={index}
        onChange={(e) => setIndex(Number(e.target.value))}>
        {edges.map((r, i) => <option key={r.title} value={i}>{r.title}</option>)}
      </select>
      <div aria-live="polite">
        <p><strong>В первой тройке {row.top} из {row.n}</strong></p>
        <div aria-hidden style={{display:"flex", borderRadius:8, overflow:"hidden", height:14}}>
          {outcomes.map(([title, n, color]) => (
            <div key={title} style={{width: (100 * n / row.n) + "%", background:color}} />
          ))}
        </div>
        {outcomes.map(([title, n, color]) => (
          <div key={title} style={{display:"flex", justifyContent:"space-between",
            gap:10, marginBlock:12, borderLeft:"5px solid "+color, paddingLeft:10}}>
            <span>{title}</span><strong>{n}</strong>
          </div>
        ))}
      </div>
      <small>Если опечатка образует другое словарное слово, поиск сохраняет его. В таком случае исходная форма не попадает в подсказки.</small>
    </section>
  );
}

function DictionaryStats({ words }: { words: number }) {
  const [kind, select] = useState("total");
  const [metric, change] = useState("list");
  const rows = measurements.filter(
    (r) => r.kind === kind && r.method !== "split",
  );
  const timing = metric === "time";
  const max = timing ? Math.max(...rows.map((r) => r.ms)) : 100;
  const spaces = measurements.find(
    (r) => r.method === "split" && r.kind === "total",
  )!;
  return (
    <>

      <section className="card">
        <h3>Как словарь исправляет опечатки</h3>
        <p>
          Сейчас в словаре {words.toLocaleString("ru")} словоформ. На графике
          показан контрольный эксперимент на 30 000 словоформ в PostgreSQL
          17.12.
        </p>
        <div className="row">
          <select
            aria-label="Вид ошибки"
            value={kind}
            onChange={(e) => select(e.target.value)}
          >
            {Object.entries(groups).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <select
            aria-label="Показатель"
            value={metric}
            onChange={(e) => change(e.target.value)}
          >
            <option value="list">В первой тройке</option>
            <option value="first">На первом месте</option>
            <option value="time">Медиана времени</option>
          </select>
        </div>
        <p>
          {rows[0].n} запросов на метод ·{" "}
          {timing ? "Меньше времени лучше" : "Больше попаданий лучше"}
        </p>
        {rows.map((r) => {
          const count = metric === "first" ? r.first : r.list;
          const value = timing ? r.ms : (100 * count) / r.n;
          return (
            <div key={r.method} style={{ marginBlock: 20 }}>
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  gap: 6,
                }}
              >
                <span>{methods[r.method as keyof typeof methods]}</span>
                <strong>
                  {timing
                    ? value.toFixed(3).replace(".", ",") + " мс"
                    : count +
                      " из " +
                      r.n +
                      " · " +
                      value.toFixed(2).replace(".", ",") +
                      "%"}
                </strong>
              </div>
              <div
                aria-hidden
                style={{
                  background: "#84989130",
                  borderRadius: 8,
                  marginTop: 8,
                }}
              >
                <div
                  style={{
                    width: (100 * value) / max + "%",
                    background: r.method === "bounded" ? "#118874" : "#758ca2",
                    height: 12,
                    borderRadius: 8,
                  }}
                />
              </div>
            </div>
          );
        })}
        <small>
          Все запросы содержат искусственную ошибку. Точное совпадение не может
          вернуть исходное слово после изменения. Время измерено на тестовом
          сервере без передачи данных в браузер.
        </small>
      </section>
      <EdgeStudy />
      <section className="card" style={{ marginTop: 20 }}>
        <h3>Восстановление пробела</h3>
        <p>
          Верное разбиение оказалось первым в {spaces.first} из {spaces.n}{" "}
          случаев. В каждой паре оба слова были в словаре и содержали от пяти до
          девяти букв.
        </p>
      </section>
    </>
  );
}

// docs/practice/v3.csv in V1, V2, V3 order. Checked by test_history.py.
const ocrData = {"adapt": [[1500, 486, 0.06277748840439516, 0.2505957108816521], [1500, 1003, 0.029863333085299006, 0.12112787926926132], [1500, 1231, 0.018329736835578044, 0.07333862854117024]], "large": [[5000, 4336, 0.00745813843645727, 0.03705677392908383], [5000, 3979, 0.015228619749211525, 0.06673498667759786], [5000, 4366, 0.007549555863666143, 0.03824554211928674]], "scans": [[5, 0, 0.22615476904619075, 0.7236238532110092], [5, 0, 0.16936612677464508, 0.591743119266055], [5, 0, 0.14077184563087383, 0.5091743119266054]], "extra": [[10, 0, 0.7005946618724934, 1.1194563662374821], [10, 0, 0.6715530355414189, 1.067238912732475], [10, 0, 0.5457059881067625, 0.902002861230329]], "body": [[10, 0, 0.2960862951182409, 0.7725321888412017], [10, 0, 0.24837505186004702, 0.6824034334763949], [10, 0, 0.22168441432720232, 0.6094420600858369]]};
const samples = {
  large: "Основной тест",
  adapt: "Сложные строки",
  scans: "Книжные сканы",
  extra: "Страницы со сносками",
  body: "Текст без сносок",
};
const percent = (v: number) =>
  v.toLocaleString("ru-RU", {
    style: "percent",
    minimumFractionDigits: 2,
    maximumFractionDigits: 3,
  });
export default function Analytics({ words }: { words: number }) {
  const [ocr, show] = useState(true);
  const [group, select] = useState<keyof typeof samples>("large");
  const run = group === "large" || group === "adapt" ? hybridRun[group] : null;
  const pages = !run;
  const labels = run ? ["Базовая", "V1", "V2", "V3", "Гибрид"] : ["V1", "V2", "V3"];
  const rows = run
    ? (["Базовая", "V1", "V2", "V3", "hybrid"] as const).map(key => {
        const { lines, exact, CER, WER } = run.metrics[key];
        return [lines, exact, CER, WER];
      })
    : ocrData[group];
  const best = Math.min(...rows.map((r) => r[2]));
  return (
    <>
      <h1>Аналитика</h1>
      <div className="studies">
        <button aria-pressed={ocr} onClick={() => show(true)}>
          Распознавание
        </button>
        <button aria-pressed={!ocr} onClick={() => show(false)}>
          Словарь PostgreSQL
        </button>
      </div>
      {!ocr ? (
        <DictionaryStats words={words} />
      ) : (
        <section className="card comparison">
          <h3>Сравнение моделей PaddleOCR</h3>
          <p>
            {run
              ? "Пять режимов на одних и тех же синтетических строках до ручной правки."
              : "На книжных страницах проверены три версии PaddleOCR. Для гибрида замеров на страницах нет."}
          </p>
          <label>
            Выборка
            <select
              value={group}
              onChange={(e) => select(e.target.value as keyof typeof samples)}
            >
              {(Object.keys(samples) as (keyof typeof samples)[]).map((k) => (
                <option key={k} value={k}>
                  {samples[k]} · {ocrData[k][0][0].toLocaleString("ru-RU")}
                </option>
              ))}
            </select>
          </label>
          <div className="chart" aria-live="polite">
            <small>
              Тест на {rows[0][0].toLocaleString("ru-RU")}{" "}
              {pages ? "страницах" : "строках"} · Чем меньше CER и WER, тем
              лучше
            </small>
            {rows.map(([n, exact, cer, wer], i) => (
              <div className="modelRow" key={i}>
                <strong>{labels[i]}</strong>
                {!pages && (
                  <div>
                    <small>Точно прочитано</small>
                    {exact.toLocaleString("ru-RU")} · {percent(exact / n)}
                  </div>
                )}
                <div>
                  <small>CER</small>
                  {percent(cer)}
                </div>
                <div>
                  <small>WER</small>
                  {percent(wer)}
                </div>
                <div className="cerBar" aria-hidden="true">
                  <div
                    style={{
                      width:
                        (100 * cer) / Math.max(...rows.map((x) => x[2])) + "%",
                      background: cer === best ? "#56c5ae" : "#7e94a9",
                    }}
                  />
                </div>
              </div>
            ))}
            <p>
              Полосы показывают CER относительно наибольшей ошибки в этой
              выборке. Минимальный CER у режима «{labels[rows.findIndex((r) => r[2] === best)]}».
            </p>
          </div>
          <small>
            CER учитывает ошибки в символах, WER — в словах. Вставки лишних слов
            могут поднять WER выше 100 %.{" "}
            {pages && "На плотных страницах стоит также проверить Tesseract."}
          </small>
          {run && (
            <p aria-live="polite">
              Гибрид прочитал без ошибок на {run.metrics.hybrid.exact - run.metrics.V3.exact} строк больше, чем V3.
              {" "}На проверку отмечено {run.review.toLocaleString("ru-RU")} из {run.size.toLocaleString("ru-RU")}
              {" "}({percent(run.review / run.size)}). Модели разошлись в ответах или уверенность была ниже 80 %.
              {" "}Отметка не означает, что в строке есть ошибка.
            </p>
          )}
        </section>
      )}
    </>
  );
}
