/** Every user-visible Spanish string of the app. */
import type { ErrorCode } from "../api/errorCodes";
import type { ErrorParams, JobKind, Speaker } from "../api/types";

/** Renders a param as text, using a dash when it is missing. */
function text(value: unknown): string {
  if (value === undefined || value === null || value === "") return "—";
  if (Array.isArray(value)) return value.map(text).join(", ");
  return String(value);
}

const SYNTHESIS_REASONS: Record<string, string> = {
  reference_unreadable: "no se pudo leer el audio de referencia del perfil",
  empty: "el audio salió vacío",
  invalid_samples: "el audio tiene muestras no válidas",
  silent: "el audio salió en silencio",
};

const BUSY_KINDS: Record<JobKind, string> = {
  create_profile: "creando un perfil",
  generate: "generando audio",
  transform: "transformando un audio",
};

type ErrorMessage = (params: ErrorParams) => string;

/** Spanish message for every error code of the API contract. */
export const errorMessages: Record<ErrorCode, ErrorMessage> = {
  invalid_profile_name: (p) =>
    `El nombre «${text(p.name)}» no es válido: usa solo minúsculas, dígitos, - y _.`,
  profile_exists: (p) => `Ya existe un perfil llamado «${text(p.name)}».`,
  profile_not_found: (p) =>
    p.name ? `No existe el perfil «${text(p.name)}».` : "Todavía no hay perfiles. Crea uno primero.",
  profile_incomplete: (p) =>
    `El perfil «${text(p.name)}» está incompleto: falta ${text(p.file)} o no se puede usar.`,
  audio_not_found: (p) => `No se encontró el archivo de audio ${text(p.file)}.`,
  unsupported_audio: (p) =>
    `El formato ${text(p.extension)} no es compatible. Formatos admitidos: ${text(p.supported)}.`,
  undecodable_audio: (p) => `No se pudo leer el audio ${text(p.file)}.`,
  invalid_timestamp: (p) =>
    `«${text(p.value)}» no es un tiempo válido. Usa SS, MM:SS o HH:MM:SS.`,
  segment_out_of_range: (p) =>
    `El tramo elegido (inicio ${text(p.start)}, fin ${text(p.end)}) está fuera del audio` +
    (p.duration === undefined || p.duration === null ? "." : `, que dura ${text(p.duration)} s.`),
  segment_too_short: (p) =>
    `El tramo dura ${text(p.length)} s; el mínimo es ${text(p.minimum)} s.`,
  segment_silent: () => "El tramo elegido está en silencio.",
  no_speech: () => "No se detectó voz en el audio.",
  text_blank: () => "Escribe un texto.",
  text_too_long: (p) =>
    `El texto tiene ${text(p.length)} caracteres; el máximo es ${text(p.max)}.`,
  output_truncated: () =>
    "El modelo no terminó de generar el audio. Prueba con un texto más corto u otra variante.",
  synthesis_failed: (p) => {
    const reason = typeof p.reason === "string" ? SYNTHESIS_REASONS[p.reason] : undefined;
    return `El modelo produjo un audio inutilizable${reason ? ` (${reason})` : ""}. Prueba otra variante.`;
  },
  unknown_speaker: (p) => `La transformación «${text(p.speaker)}» no existe.`,
  no_voice: () => "No se encontró voz para transformar.",
  transform_failed: (p) =>
    p.speaker
      ? `La transformación «${speakerLabel(String(p.speaker))}» produjo un audio inutilizable.`
      : "La transformación produjo un audio inutilizable.",
  invalid_output: () => "La ruta de salida no es un archivo .wav válido.",
  invalid_seed: (p) => `La semilla debe ser un número entero entre 0 y ${text(p.max)}.`,
  busy: (p) => {
    if (p.name) return `El perfil «${text(p.name)}» está en uso por un trabajo en curso.`;
    const kind = typeof p.kind === "string" ? BUSY_KINDS[p.kind as JobKind] : undefined;
    return `Ya hay un trabajo en curso${kind ? ` (${kind})` : ""}. Espera a que termine.`;
  },
  invalid_path: (p) => `La ruta «${text(p.path)}» no es un audio .wav dentro de out/.`,
  audio_file_not_found: (p) => `No existe el audio «${text(p.path)}».`,
  upload_too_large: (p) => `El archivo supera el máximo de ${text(p.max_mb)} MB.`,
  invalid_request: (p) => {
    const errors = Array.isArray(p.errors) ? (p.errors as { message?: unknown }[]) : [];
    const details = errors.map((e) => text(e.message)).join("; ");
    return `La solicitud no es válida${details ? `: ${details}` : ""}.`;
  },
  job_not_found: (p) => `No se encontró el trabajo ${text(p.id)}.`,
  not_found: () => "Esa ruta de la API no existe.",
  method_not_allowed: () => "Esa operación no está permitida en esta ruta de la API.",
  ffmpeg_missing: (p) => `Falta ${text(p.tool ?? "ffmpeg")} en el sistema. Instala ffmpeg.`,
  internal_error: () => "Error inesperado del servidor. Revisa el log del servidor.",
};

/** Generic message for codes the app does not know, followed by the English detail. */
export function unknownErrorMessage(code: string, detail: string): string {
  return `Ocurrió un error (${code}). Detalle: ${detail}`;
}

export const NETWORK_ERROR_MESSAGE = "No se pudo conectar con el servidor. ¿Está en marcha tts-web?";

interface SpeakerText {
  label: string;
  description: string;
}

/** Spanish label and description of each speaker transformation. */
export const speakerTexts: Record<Speaker, SpeakerText> = {
  deep: { label: "Grave", description: "un poco más grave, timbre más grande" },
  bright: { label: "Brillante", description: "un poco más aguda, timbre más chico" },
  masculine: { label: "Masculina", description: "hacia un tono masculino típico" },
  feminine: { label: "Femenina", description: "hacia un tono femenino típico" },
};

/** Returns the Spanish label of a speaker name, or the name itself if unknown. */
export function speakerLabel(name: string): string {
  return name in speakerTexts ? speakerTexts[name as Speaker].label : name;
}

/** Returns "Label: description" for a speaker select option. */
export function speakerOption(name: Speaker): string {
  const { label, description } = speakerTexts[name];
  return `${label}: ${description}`;
}

/** Status-strip label of a running job. */
export const runningJobLabels: Record<JobKind, string> = {
  create_profile: "Creando perfil…",
  generate: "Generando audio…",
  transform: "Transformando audio…",
};

export const es = {
  app: {
    title: "Clonación de voz",
    tabsLabel: "Modelos",
  },
  status: {
    label: "Estado",
    modelLoaded: "Modelo cargado",
    releasesIn: (clock: string) => `Modelo cargado · se libera en ${clock}`,
    modelFree: "Modelo libre en memoria",
    unknown: "Consultando estado…",
    noJob: "Sin trabajos en curso",
  },
  busy: {
    reason: "Hay un trabajo en curso; espera a que termine para iniciar otro.",
  },
  profiles: {
    heading: "Perfiles",
    empty: "Todavía no hay perfiles. Crea el primero con el formulario de abajo.",
    loading: "Cargando perfiles…",
    duration: "Duración",
    source: "Archivo de origen",
    transcript: "Transcripción",
    noTranscript: "Sin transcripción",
    editTranscript: "Editar transcripción",
    transcriptLabel: (name: string) => `Transcripción de ${name}`,
    save: "Guardar",
    saving: "Guardando…",
    saved: "Transcripción guardada.",
    close: "Cerrar",
    review: "Revisa que el texto coincida exactamente con lo que se dice en el audio.",
    delete: "Borrar",
    confirmDelete: (name: string) =>
      `¿Borrar el perfil ${name}? Los audios generados no se borran.`,
    confirmYes: "Sí, borrar",
    cancel: "Cancelar",
  },
  createProfile: {
    heading: "Crear perfil",
    name: "Nombre",
    nameHint: "Minúsculas, dígitos, - y _.",
    file: "Audio de referencia (.wav o .mp3)",
    fileInfo: (name: string, size: string) => `${name} · ${size}`,
    fileTooLarge: (size: string, maxMb: number) =>
      `El archivo pesa ${size}; el máximo es ${maxMb} MB.`,
    fileMissing: "Elige un archivo de audio.",
    start: "Inicio",
    end: "Fin",
    timePlaceholder: "00:42",
    timeHint: "Opcional: recorta el audio (SS, MM:SS o HH:MM:SS).",
    submit: "Crear perfil",
    explanation:
      "Tarda unos segundos: Whisper transcribe el audio para obtener el texto de referencia.",
  },
  generate: {
    heading: "Generar",
    profile: "Perfil",
    noProfiles: "Crea un perfil primero.",
    text: "Texto",
    counter: (count: number, max: number) => `${count}/${max}`,
    tooLong: (max: number) => `El texto supera los ${max} caracteres.`,
    speaker: "Transformación de voz",
    noSpeaker: "Ninguno",
    advanced: "Avanzado",
    seed: "Semilla",
    seedHint: "Número entero. La misma semilla con el mismo texto da el mismo resultado.",
    invalidSeed: "La semilla debe ser un número entero entre 0 y 18446744073709551615.",
    submit: "Generar",
    variant: "Otra variante",
    explanation:
      "Tarda entre 1 y 3 minutos. El primero después de una pausa también carga el modelo en memoria.",
    latest: "Último audio generado",
  },
  audios: {
    heading: "Audios",
    empty: "Todavía no hay audios. Los audios que generes aparecerán aquí.",
    loading: "Cargando audios…",
    rootFolder: "out/",
    folder: (folder: string) => `out/${folder}/`,
    duration: "Duración",
    date: "Fecha",
    profile: "Perfil",
    seed: "Semilla",
    speaker: "Voz",
    transformedFrom: "Transformado de",
    text: "Texto",
    download: "Descargar",
    transformLabel: "Transformación",
    transformAll: "Todos",
    transform: "Transformar",
    transformNote: "Si ya existe esa transformación, se reemplaza.",
  },
  units: {
    unknown: "—",
  },
};
