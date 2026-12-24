import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ChangeEvent, type FormEvent, useState } from "react";
import { AI_USAGE_KEY } from "../../lib/aiLimits";
import { type SupplementItem, type SupplementLabel, api } from "../../lib/api";
import { dayLabel, toIsoDay } from "../../lib/diary";
import { shrinkPhoto } from "../../lib/label";
import { INVALID, formatDecimal, parseDecimal } from "../../lib/number";
import { type SupplementPutInput, mutationKeys } from "../../lib/offline";
import {
  AMOUNT_UNITS,
  EXTRA_UNITS,
  OTHER,
  type SupplementRow,
  rowsFromItem,
  rowsFromLabel,
  splitRows,
  unitsFor,
} from "../../lib/supplements";
import { useNutrients } from "../diet/FoodMicros";

/**
 * Dodanie albo zmiana suplementu: nazwa, dawka i skład. Od 30.11.2026 także składniki spoza
 * listy witamin (kolagen), porcja z etykiety inna niż brana (5 g z 20 g; przelicza serwer),
 * suplement na jeden dzień i zdjęcie etykiety.
 */
export function SupplementForm({
  day,
  current,
  onDone,
}: {
  /** Oglądany dzień: jego dotyczy „Tylko ten dzień". */
  day: string;
  /** Zmiana istniejącego; bez niego: nowy suplement. */
  current?: SupplementItem;
  onDone?: () => void;
}) {
  const nutrients = useNutrients();
  const queryClient = useQueryClient();
  // Kofeina ma własny kafelek z godziną (08.12.2026); serwer odrzuca ją w suplemencie.
  const known = (nutrients.data ?? []).filter((n) => n.group !== "other");
  const [name, setName] = useState(current?.name ?? "");
  const [dose, setDose] = useState(current?.dose ?? "");
  const [once, setOnce] = useState(Boolean(current?.only_on));
  const [portion, setPortion] = useState(current?.serving_amount != null);
  const [serving, setServing] = useState(formatDecimal(current?.serving_amount));
  const [taken, setTaken] = useState(formatDecimal(current?.taken_amount));
  const [unit, setUnit] = useState(current?.amount_unit ?? "g");
  const [rows, setRows] = useState<SupplementRow[]>(() =>
    current ? rowsFromItem(current, nutrients.data ?? []) : [],
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const put = useMutation<void, Error, SupplementPutInput>({
    mutationKey: mutationKeys.supplementPut,
  });

  const positive = (text: string) => {
    const value = parseDecimal(text);
    return value !== INVALID && value != null && value > 0 ? value : null;
  };
  const amounts = rows.map((r) => positive(r.amount));
  const servingValue = positive(serving);
  const takenValue = positive(taken);
  const rowsOk = rows.every((r, i) => amounts[i] != null && (r.nutrient_id !== OTHER || r.name.trim()));
  const portionOk = !portion || (servingValue != null && takenValue != null);
  const valid = name.trim() !== "" && rowsOk && portionOk;

  function update(index: number, change: Partial<SupplementRow>) {
    setRows(rows.map((row, i) => (i === index ? { ...row, ...change } : row)));
  }

  function chooseNutrient(index: number, id: string) {
    update(index, { nutrient_id: id, unit: unitsFor(id)[0] });
  }

  async function onPhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const label = await api.post<SupplementLabel>(
        "/api/ai/supplement/label",
        await shrinkPhoto(file),
      );
      if (label.name && !name.trim()) setName(label.name);
      setRows(rowsFromLabel(label));
      if (label.serving_amount != null) {
        setPortion(true);
        setServing(formatDecimal(label.serving_amount));
        setTaken(formatDecimal(label.serving_amount));
        setUnit(label.amount_unit ?? "g");
      }
      void queryClient.invalidateQueries({ queryKey: AI_USAGE_KEY });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!valid) return;
    put.mutate({
      id: current?.id ?? crypto.randomUUID(),
      name: name.trim(),
      dose: dose.trim() || null,
      ...splitRows(rows, amounts as number[]),
      serving_amount: portion ? servingValue : null,
      taken_amount: portion ? takenValue : null,
      amount_unit: portion ? unit : null,
      only_on: once ? (current?.only_on ?? day) : null,
    });
    if (!current) {
      setName("");
      setDose("");
      setOnce(false);
      setPortion(false);
      setServing("");
      setTaken("");
      setUnit("g");
      setRows([]);
    }
    onDone?.();
  }

  return (
    <form className="card suppform" onSubmit={submit}>
      <h2>{current ? `Zmień: ${current.name}` : "Dodaj suplement"}</h2>
      {/* Stały suplement nie staje się jednorazowym: zostałby bez dnia w historii. */}
      {(!current || current.only_on) && (
        <fieldset className="segmented">
          <legend className="visually-hidden">Jak długo</legend>
          {[
            { value: false, label: "Na stałe" },
            {
              value: true,
              label: `Tylko ${dayLabel(current?.only_on ?? day, toIsoDay(new Date())).toLowerCase()}`,
            },
          ].map(({ value, label }) => (
            <label key={label} className={once === value ? "active" : ""}>
              <input
                type="radio"
                name="supp-once"
                checked={once === value}
                onChange={() => setOnce(value)}
              />
              {label}
            </label>
          ))}
        </fieldset>
      )}
      <label className={busy ? "file ai busy" : "file ai"}>
        {busy ? "Przepisuję etykietę…" : "Zdjęcie etykiety (AI)"}
        <input type="file" accept="image/*" disabled={busy} onChange={onPhoto} />
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="row">
        <label>
          Nazwa
          <input
            value={name}
            maxLength={80}
            placeholder="np. Kreatyna"
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="dose">
          Dawka
          <input
            value={dose}
            maxLength={40}
            placeholder={portion && takenValue ? `${formatDecimal(takenValue)} ${unit}` : "np. 5 g"}
            onChange={(e) => setDose(e.target.value)}
          />
        </label>
      </div>

      <label className="dish-check">
        <input type="checkbox" checked={portion} onChange={(e) => setPortion(e.target.checked)} />
        Biorę inną ilość niż porcja z etykiety
      </label>
      {portion && (
        <div className="row">
          <label>
            Na etykiecie
            <input
              inputMode="decimal"
              value={serving}
              aria-invalid={servingValue == null}
              onChange={(e) => setServing(e.target.value)}
            />
          </label>
          <label>
            Biorę
            <input
              inputMode="decimal"
              value={taken}
              aria-invalid={takenValue == null}
              onChange={(e) => setTaken(e.target.value)}
            />
          </label>
          <label>
            Jednostka
            <select value={unit} onChange={(e) => setUnit(e.target.value)}>
              {AMOUNT_UNITS.map((u) => (
                <option key={u} value={u}>
                  {u}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      <fieldset className="suppmicros">
        <legend>
          {portion ? "Skład porcji z etykiety (przeliczy się na Twoją)" : "Skład jednej dawki"}
        </legend>
        {rows.length === 0 && (
          <p className="muted">
            Opcjonalnie. Witaminy i minerały liczą się do norm w widoku tygodnia, inne składniki
            (np. kolagen) są do wiadomości.
          </p>
        )}
        {rows.map((row, index) => (
          <div key={index} className="supp-part">
            {row.nutrient_id === OTHER && (
              <input
                aria-label="Nazwa składnika"
                value={row.name}
                maxLength={80}
                placeholder="np. Kolagen"
                aria-invalid={!row.name.trim()}
                onChange={(e) => update(index, { name: e.target.value })}
              />
            )}
            <div className="micro-row">
              <select
                aria-label="Składnik"
                value={row.nutrient_id}
                onChange={(e) => chooseNutrient(index, e.target.value)}
              >
                <option value={OTHER}>Inny składnik</option>
                {known.map((n) => (
                  <option
                    key={n.id}
                    value={n.id}
                    disabled={n.id !== row.nutrient_id && rows.some((r) => r.nutrient_id === n.id)}
                  >
                    {n.name_pl}
                  </option>
                ))}
              </select>
              <input
                aria-label="Ilość"
                inputMode="decimal"
                value={row.amount}
                aria-invalid={amounts[index] == null}
                onChange={(e) => update(index, { amount: e.target.value })}
              />
              <select
                aria-label="Jednostka"
                value={row.unit}
                onChange={(e) => update(index, { unit: e.target.value })}
              >
                {(row.nutrient_id === OTHER ? EXTRA_UNITS : unitsFor(row.nutrient_id)).map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="forget"
                aria-label="Usuń składnik"
                onClick={() => setRows(rows.filter((_, i) => i !== index))}
              >
                ✕
              </button>
            </div>
          </div>
        ))}
        <div className="row">
          <button
            type="button"
            className="link"
            disabled={!known.some((n) => !rows.some((r) => r.nutrient_id === n.id))}
            onClick={() => {
              const free = known.find((n) => !rows.some((r) => r.nutrient_id === n.id));
              if (free) {
                setRows([
                  ...rows,
                  { nutrient_id: free.id, name: "", amount: "", unit: unitsFor(free.id)[0] },
                ]);
              }
            }}
          >
            + Witamina lub minerał
          </button>
          <button
            type="button"
            className="link"
            onClick={() => setRows([...rows, { nutrient_id: OTHER, name: "", amount: "", unit: "mg" }])}
          >
            + Inny składnik
          </button>
        </div>
      </fieldset>

      <div className="row">
        <button type="submit" className={current ? "primary" : ""} disabled={!valid || busy}>
          {current ? "Zapisz zmiany" : once ? "Dodaj i odhacz" : "Dodaj do listy"}
        </button>
        {current && (
          <button type="button" onClick={onDone}>
            Anuluj
          </button>
        )}
      </div>
    </form>
  );
}
