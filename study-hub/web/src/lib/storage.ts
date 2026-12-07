import { useCallback, useEffect, useMemo, useState } from 'react';

export const STORAGE_NS = 'agent-learning:v1:';
export const STORAGE_EVENT = 'agent-learning:storage-change';

const canUseDOM = () => typeof window !== 'undefined' && typeof window.localStorage !== 'undefined';

type StorageChangeDetail = { key?: string };

function namespaced(key: string) {
  return STORAGE_NS + key;
}

function emitStorageChange(key?: string) {
  if (!canUseDOM()) return;
  window.dispatchEvent(new CustomEvent<StorageChangeDetail>(STORAGE_EVENT, { detail: { key } }));
}

export function getStored<T>(key: string, fallback: T): T {
  if (!canUseDOM()) return fallback;
  try {
    const raw = window.localStorage.getItem(namespaced(key));
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

export function setStored<T>(key: string, value: T) {
  if (!canUseDOM()) return;
  try {
    window.localStorage.setItem(namespaced(key), JSON.stringify(value));
  } catch {
    // localStorage may be full or unavailable; progress should never break reading.
  }
  emitStorageChange(key);
}

export function removeStored(key: string) {
  if (!canUseDOM()) return;
  window.localStorage.removeItem(namespaced(key));
  emitStorageChange(key);
}

export function storedKeys() {
  if (!canUseDOM()) return [] as string[];
  const out: string[] = [];
  for (let i = 0; i < window.localStorage.length; i += 1) {
    const key = window.localStorage.key(i);
    if (key?.startsWith(STORAGE_NS)) out.push(key.slice(STORAGE_NS.length));
  }
  return out;
}

function getRaw(key: string): string | null {
  if (!canUseDOM()) return null;
  return window.localStorage.getItem(key);
}

function setRaw(key: string, value: string) {
  if (!canUseDOM()) return;
  window.localStorage.setItem(key, value);
  emitStorageChange(key);
}

function removeRaw(key: string) {
  if (!canUseDOM()) return;
  window.localStorage.removeItem(key);
  emitStorageChange(key);
}

function getRawJson<T>(key: string, fallback: T): T {
  try {
    const raw = getRaw(key);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

function setRawJson<T>(key: string, value: T) {
  setRaw(key, JSON.stringify(value));
}

/* ---------- reactive storage ---------- */

function useStorageRevision() {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const bump = () => setRevision((v) => v + 1);
    const onStorage = (event: StorageEvent) => {
      if (!event.key || event.key.startsWith(STORAGE_NS) || event.key === 'algo.done' || event.key.startsWith('algo.code.')) bump();
    };
    window.addEventListener(STORAGE_EVENT, bump as EventListener);
    window.addEventListener('storage', onStorage);
    return () => {
      window.removeEventListener(STORAGE_EVENT, bump as EventListener);
      window.removeEventListener('storage', onStorage);
    };
  }, []);
  return revision;
}

/* ---------- progress ---------- */

export interface ProgressState {
  mastered: number[];
  read: number[];
  practice: string[];
  algo: number;
}

export const DEFAULT_PROGRESS: ProgressState = {
  mastered: [],
  read: [],
  practice: [],
  algo: 0,
};

function uniqueNumbers(value: unknown): number[] {
  if (!Array.isArray(value)) return [];
  return [...new Set(value.map((v) => Number(v)).filter((v) => Number.isFinite(v)))];
}

function uniqueStrings(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return [...new Set(value.filter((v): v is string => typeof v === 'string' && v.length > 0))];
}

export function normalizeProgress(value: unknown): ProgressState {
  const input = (value && typeof value === 'object' ? value : {}) as Partial<ProgressState>;
  return {
    mastered: uniqueNumbers(input.mastered),
    read: uniqueNumbers(input.read),
    practice: uniqueStrings(input.practice),
    algo: Number.isFinite(Number(input.algo)) ? Number(input.algo) : 0,
  };
}

export function getProgress(): ProgressState {
  return normalizeProgress(getStored<Partial<ProgressState>>('progress', DEFAULT_PROGRESS));
}

export function saveProgress(progress: ProgressState) {
  setStored('progress', normalizeProgress(progress));
}

export function updateProgress(updater: (progress: ProgressState) => ProgressState) {
  const next = updater(getProgress());
  saveProgress(next);
  return next;
}

function toggleValue<T>(list: T[], value: T) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

export function toggleMastered(moduleNumber: number) {
  return updateProgress((p) => ({ ...p, mastered: toggleValue(p.mastered, moduleNumber) }));
}

export function toggleRead(moduleNumber: number) {
  return updateProgress((p) => ({ ...p, read: toggleValue(p.read, moduleNumber) }));
}

export function togglePractice(slug: string) {
  return updateProgress((p) => ({ ...p, practice: toggleValue(p.practice, slug) }));
}

export function useProgress() {
  const revision = useStorageRevision();
  const progress = useMemo(() => getProgress(), [revision]);
  return {
    progress,
    toggleMastered,
    toggleRead,
    togglePractice,
    saveProgress,
  };
}

/* ---------- theme and font scale ---------- */

export type ThemeMode = 'dark' | 'light';

export function getThemeMode(): ThemeMode {
  const raw = getRaw(namespaced('theme'));
  if (raw === 'light' || raw === 'dark') return raw;
  try {
    const parsed = JSON.parse(raw || 'null');
    if (parsed === 'light' || parsed === 'dark') return parsed;
  } catch {
    // ignore malformed legacy values
  }
  return 'dark';
}

export function applyThemeMode(mode: ThemeMode) {
  if (!canUseDOM()) return;
  document.documentElement.dataset.theme = mode;
  document.documentElement.style.colorScheme = mode;
}

export function setThemeMode(mode: ThemeMode) {
  // Legacy theme is intentionally a raw string, not JSON: site.js/chrome.py read it this way.
  setRaw(namespaced('theme'), mode);
  applyThemeMode(mode);
}

export function useThemeMode() {
  useStorageRevision();
  const mode = getThemeMode();
  const setMode = useCallback((next: ThemeMode) => setThemeMode(next), []);
  const toggle = useCallback(() => setThemeMode(getThemeMode() === 'dark' ? 'light' : 'dark'), []);
  return { mode, setMode, toggle };
}

export const FONT_STEPS = [0.85, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5];

export function getFontScale() {
  const raw = getRaw(namespaced('fontScale'));
  const parsed = raw ? Number.parseFloat(raw) : 1;
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 1;
}

export function applyFontScale(scale: number) {
  if (!canUseDOM()) return;
  document.documentElement.style.setProperty('--user-scale', String(scale));
}

export function setFontScale(scale: number) {
  setStored('fontScale', scale);
  applyFontScale(scale);
}

export function stepFontScale(direction: 1 | -1) {
  const current = getFontScale();
  let index = FONT_STEPS.indexOf(current);
  if (index < 0) {
    index = FONT_STEPS.reduce(
      (best, step, i) => (Math.abs(step - current) < Math.abs(FONT_STEPS[best] - current) ? i : best),
      2,
    );
  }
  const next = FONT_STEPS[Math.min(FONT_STEPS.length - 1, Math.max(0, index + direction))];
  setFontScale(next);
  return next;
}

export function useFontScale() {
  useStorageRevision();
  return {
    scale: getFontScale(),
    setScale: setFontScale,
    stepUp: () => stepFontScale(1),
    stepDown: () => stepFontScale(-1),
  };
}

/* ---------- checkbox state (v2, plus legacy array migration) ---------- */

export interface CheckboxStateV2 {
  v: 2;
  checked: Record<string, boolean>;
}

export function checkboxStorageKey(pageKey: string) {
  return `cb:${pageKey}`;
}

function normalizeCheckboxState(value: unknown): CheckboxStateV2 {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    const input = value as Partial<CheckboxStateV2>;
    if (input.checked && typeof input.checked === 'object') {
      const checked: Record<string, boolean> = {};
      for (const [id, checkedValue] of Object.entries(input.checked)) {
        if (checkedValue) checked[id] = true;
      }
      return { v: 2, checked };
    }
  }
  return { v: 2, checked: {} };
}

export function readCheckboxState(pageKey: string, orderedIds?: string[]): CheckboxStateV2 {
  const key = checkboxStorageKey(pageKey);
  const raw = getStored<unknown>(key, null);
  if (Array.isArray(raw)) {
    // Legacy arrays are positional. The caller passes the current DOM-order ids once,
    // then the key is atomically rewritten in v2 form and never needs migration again.
    const checked: Record<string, boolean> = {};
    raw.forEach((value, index) => {
      const id = orderedIds?.[index];
      if (value === true && id) checked[id] = true;
    });
    const migrated: CheckboxStateV2 = { v: 2, checked };
    setStored(key, migrated);
    return migrated;
  }
  return normalizeCheckboxState(raw);
}

export function writeCheckboxState(pageKey: string, checked: Record<string, boolean>) {
  const compact: Record<string, boolean> = {};
  for (const [id, value] of Object.entries(checked)) if (value) compact[id] = true;
  setStored(checkboxStorageKey(pageKey), { v: 2, checked: compact } satisfies CheckboxStateV2);
}

export function checkboxCheckedCount(pageKey: string) {
  const key = checkboxStorageKey(pageKey);
  const raw = getStored<unknown>(key, null);
  if (Array.isArray(raw)) return raw.filter(Boolean).length;
  return Object.keys(normalizeCheckboxState(raw).checked).length;
}

export function useCheckboxCount(pageKey: string) {
  useStorageRevision();
  return checkboxCheckedCount(pageKey);
}

/* ---------- quiz records ---------- */

export interface QuizRecord {
  best: number;
  passed: boolean;
  at: number;
}

export function getQuizRecord(qid: string): QuizRecord | null {
  const value = getStored<Partial<QuizRecord> | null>(`quiz:${qid}`, null);
  if (!value || typeof value !== 'object') return null;
  const best = Number(value.best || 0);
  return {
    best: Number.isFinite(best) ? best : 0,
    passed: Boolean(value.passed),
    at: Number(value.at || 0),
  };
}

export function saveQuizResult(qid: string, percentScore: number) {
  const previous = getQuizRecord(qid);
  const next: QuizRecord = {
    best: Math.max(previous?.best || 0, percentScore),
    passed: Boolean(previous?.passed || percentScore >= 80),
    at: Date.now(),
  };
  setStored(`quiz:${qid}`, next);
  return next;
}

export function useQuizRecord(qid: string | null | undefined) {
  useStorageRevision();
  return qid ? getQuizRecord(qid) : null;
}

export function useQuizRecords(qids: string[]) {
  useStorageRevision();
  return useMemo(() => {
    const out: Record<string, QuizRecord | null> = {};
    for (const qid of qids) out[qid] = getQuizRecord(qid);
    return out;
  }, [qids.join('|')]);
}

/* ---------- algo legacy keys (intentionally unprefixed, exactly like ui/algo.html) ---------- */

export type AlgoDoneMap = Record<string, number | boolean>;

export function getAlgoDone(): AlgoDoneMap {
  const value = getRawJson<AlgoDoneMap>('algo.done', {});
  return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
}

export function setAlgoDone(done: AlgoDoneMap) {
  setRawJson('algo.done', done);
}

export function markAlgoDone(id: string) {
  const done = getAlgoDone();
  done[id] = 1;
  setAlgoDone(done);
}

export function getAlgoCode(id: string, lang: string) {
  return getRaw(`algo.code.${id}.${lang}`);
}

export function setAlgoCode(id: string, lang: string, code: string) {
  setRaw(`algo.code.${id}.${lang}`, code);
}

export function resetAlgoCode(id: string, lang: string) {
  removeRaw(`algo.code.${id}.${lang}`);
}

/* ---------- export / import ---------- */

export interface ProgressExport {
  schema_version: 2;
  [key: string]: unknown;
}

export function exportProgressData(): ProgressExport {
  const out: ProgressExport = { schema_version: 2 };
  if (!canUseDOM()) return out;
  for (let i = 0; i < window.localStorage.length; i += 1) {
    const fullKey = window.localStorage.key(i);
    if (!fullKey) continue;
    if (fullKey.startsWith(STORAGE_NS)) {
      const key = fullKey.slice(STORAGE_NS.length);
      out[key] = key === 'theme' ? getThemeMode() : getStored(key, null);
    } else if (fullKey === 'algo.done' || fullKey.startsWith('algo.code.')) {
      const raw = window.localStorage.getItem(fullKey);
      if (raw !== null) {
        try {
          out[fullKey] = JSON.parse(raw);
        } catch {
          out[fullKey] = raw;
        }
      }
    }
  }
  return out;
}

function writeImportedValue(key: string, value: unknown) {
  if (key === 'algo.done') {
    setRawJson(key, value && typeof value === 'object' ? value : {});
    return;
  }
  if (key.startsWith('algo.code.')) {
    setRaw(key, typeof value === 'string' ? value : JSON.stringify(value));
    return;
  }
  if (key === 'theme' && (value === 'dark' || value === 'light')) {
    setThemeMode(value);
    return;
  }
  setStored(key, value);
}

export function importProgressData(data: unknown) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('不是有效的进度 JSON');
  }
  for (const [rawKey, value] of Object.entries(data as Record<string, unknown>)) {
    if (rawKey === 'schema_version') continue;
    const key = rawKey.startsWith(STORAGE_NS) ? rawKey.slice(STORAGE_NS.length) : rawKey;
    writeImportedValue(key, value);
  }
  emitStorageChange();
}

export function resetLearningProgress() {
  if (!canUseDOM()) return;
  const keysToDelete: string[] = [];
  for (let i = 0; i < window.localStorage.length; i += 1) {
    const fullKey = window.localStorage.key(i);
    if (!fullKey) continue;
    if (fullKey.startsWith(STORAGE_NS)) {
      const key = fullKey.slice(STORAGE_NS.length);
      if (key !== 'theme' && key !== 'fontScale') keysToDelete.push(fullKey);
    } else if (fullKey === 'algo.done' || fullKey.startsWith('algo.code.')) {
      keysToDelete.push(fullKey);
    }
  }
  keysToDelete.forEach((key) => window.localStorage.removeItem(key));
  emitStorageChange();
}

/* ---------- app boot ---------- */

export function initializeStoredPreferences() {
  applyThemeMode(getThemeMode());
  applyFontScale(getFontScale());
}
