/** Liczba dużym krojem, jednostka małym: „7 h 05 min”, „61 ms”, „48/min”. */
export function Figure({ text }: { text: string }) {
  return (
    <strong className="hlth-figure">
      {text.split(/(\d[\d\s.,]*\d|\d)/).map((part, i) =>
        i % 2 === 1 || part === "–" ? part : part && <small key={i}>{part}</small>,
      )}
    </strong>
  );
}
