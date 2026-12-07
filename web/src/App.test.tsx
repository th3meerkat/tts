import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { callsTo, errorReply, idleStatus, job, mockApi, profile, reply } from "./test/mockApi";

/** Renders the app and waits for the initial profile list. */
async function renderApp() {
  render(<App />);
  await screen.findByRole("heading", { name: "Perfiles" });
}

/** Returns the Generate section. */
function generateSection() {
  return within(screen.getByRole("region", { name: "Generar" }));
}

describe("App shell", () => {
  it("shows the title and the Fish Audio tab", async () => {
    mockApi();
    await renderApp();
    expect(screen.getByRole("heading", { level: 1, name: "Clonación de voz" })).toBeTruthy();
    const tab = screen.getByRole("tab", { name: "Fish Audio S2-Pro" });
    expect(tab.getAttribute("aria-selected")).toBe("true");
    expect(await screen.findByText("Modelo libre en memoria")).toBeTruthy();
  });

  it("shows the model countdown", async () => {
    mockApi({ "GET /api/status": reply(200, { ...idleStatus, model_loaded: true, idle_seconds_left: 102 }) });
    await renderApp();
    expect(await screen.findByText("Modelo cargado · se libera en 1:42")).toBeTruthy();
  });
});

describe("running jobs", () => {
  it("resumes a running job on load and disables every job action with a reason", async () => {
    const running = job({ started_at: new Date(Date.now() - 37_000).toISOString() });
    mockApi({
      "GET /api/jobs/current": reply(200, running),
      "GET /api/jobs/job-1": reply(200, running),
      "GET /api/profiles": reply(200, [profile("ana")]),
      "GET /api/audios": reply(200, [
        { path: "a.wav", folder: "", name: "a.wav", size: 1, duration: 2, modified: "2026-01-01T00:00:00+00:00", meta: null },
      ]),
    });
    await renderApp();
    expect(await screen.findByText(/Generando audio… 0:3\d/)).toBeTruthy();
    for (const name of ["Generar", "Otra variante", "Crear perfil", "Transformar"]) {
      const button = screen.getByRole("button", { name }) as HTMLButtonElement;
      expect(button.disabled).toBe(true);
    }
    expect(screen.getAllByText(/Hay un trabajo en curso/).length).toBeGreaterThanOrEqual(3);
  });

  it("re-enables actions and shows the new audio when the job finishes", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const running = job();
    const audio = { path: "ana-1.wav", folder: "", name: "ana-1.wav", size: 1, duration: 3, modified: "2026-01-01T00:00:00+00:00", meta: null };
    const fetchMock = mockApi({
      "GET /api/jobs/current": reply(200, running),
      "GET /api/jobs/job-1": [reply(200, running), reply(200, { ...running, status: "done", result: audio })],
      "GET /api/profiles": reply(200, [profile("ana")]),
    });
    await renderApp();
    await screen.findByText(/Generando audio…/);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3_100);
    });
    const latest = await generateSection().findByText("Último audio generado");
    expect(latest).toBeTruthy();
    expect(document.querySelector('audio[src="/api/audio-files/ana-1.wav"]')).toBeTruthy();
    expect((generateSection().getByRole("button", { name: "Generar" }) as HTMLButtonElement).disabled).toBe(
      true, // text is still blank
    );
    expect(screen.queryByText(/Hay un trabajo en curso/)).toBeNull();
    expect(callsTo(fetchMock, "GET", "/api/audios").length).toBeGreaterThanOrEqual(2);
  });

  it("shows a busy error from the API and refreshes the state", async () => {
    const fetchMock = mockApi({
      "GET /api/profiles": reply(200, [profile("ana")]),
      "POST /api/generate": errorReply(409, "busy", { job_id: "x", kind: "transform" }),
    });
    await renderApp();
    const section = generateSection();
    fireEvent.change(section.getByLabelText("Texto"), { target: { value: "Hola" } });
    const statusCallsBefore = callsTo(fetchMock, "GET", "/api/status").length;
    fireEvent.click(section.getByRole("button", { name: "Generar" }));
    const alert = await section.findByRole("alert");
    expect(alert.textContent).toContain("Ya hay un trabajo en curso (transformando un audio)");
    await waitFor(() =>
      expect(callsTo(fetchMock, "GET", "/api/status").length).toBeGreaterThan(statusCallsBefore),
    );
  });
});

describe("Generar", () => {
  it("counts characters live and blocks blank or over-limit text", async () => {
    mockApi({ "GET /api/profiles": reply(200, [profile("ana")]) });
    await renderApp();
    const section = generateSection();
    const submit = section.getByRole("button", { name: "Generar" }) as HTMLButtonElement;
    expect(section.getByText("0/400")).toBeTruthy();
    expect(submit.disabled).toBe(true);

    fireEvent.change(section.getByLabelText("Texto"), { target: { value: "   " } });
    expect(submit.disabled).toBe(true);

    fireEvent.change(section.getByLabelText("Texto"), { target: { value: "Hola" } });
    expect(section.getByText("4/400")).toBeTruthy();
    expect(submit.disabled).toBe(false);

    fireEvent.change(section.getByLabelText("Texto"), { target: { value: "a".repeat(401) } });
    expect(section.getByText("401/400")).toBeTruthy();
    expect(submit.disabled).toBe(true);
    expect(section.getByText("El texto supera los 400 caracteres.")).toBeTruthy();
  });

  it("sends the seed field with Generar", async () => {
    const fetchMock = mockApi({
      "GET /api/profiles": reply(200, [profile("ana")]),
      "POST /api/generate": reply(202, job()),
    });
    await renderApp();
    const section = generateSection();
    fireEvent.change(section.getByLabelText("Texto"), { target: { value: "Hola" } });
    fireEvent.change(section.getByLabelText("Semilla"), { target: { value: "18446744073709551615" } });
    fireEvent.change(section.getByLabelText("Transformación de voz"), { target: { value: "deep" } });
    fireEvent.click(section.getByRole("button", { name: "Generar" }));
    await waitFor(() => expect(callsTo(fetchMock, "POST", "/api/generate")).toHaveLength(1));
    expect(callsTo(fetchMock, "POST", "/api/generate")[0]).toBe(
      '{"profile":"ana","text":"Hola","speaker":"deep","seed":18446744073709551615}',
    );
  });

  it("Otra variante sends a new random seed and writes it back into the field", async () => {
    const fetchMock = mockApi({
      "GET /api/profiles": reply(200, [profile("ana")]),
      "POST /api/generate": reply(202, job()),
    });
    await renderApp();
    const section = generateSection();
    const seedField = section.getByLabelText("Semilla") as HTMLInputElement;
    expect(seedField.value).toBe("42");
    fireEvent.change(section.getByLabelText("Texto"), { target: { value: "Hola" } });
    fireEvent.click(section.getByRole("button", { name: "Otra variante" }));
    await waitFor(() => expect(callsTo(fetchMock, "POST", "/api/generate")).toHaveLength(1));
    const sent = JSON.parse(String(callsTo(fetchMock, "POST", "/api/generate")[0])) as { seed: number };
    expect(sent.seed).not.toBe(42);
    expect(sent.seed).toBeGreaterThanOrEqual(0);
    expect(sent.seed).toBeLessThanOrEqual(2 ** 31 - 1);
    expect(seedField.value).toBe(String(sent.seed));
  });
});

describe("Perfiles", () => {
  it("asks for an inline confirmation before deleting a profile", async () => {
    const fetchMock = mockApi({
      "GET /api/profiles": [reply(200, [profile("ana")]), reply(200, [])],
      "DELETE /api/profiles/ana": reply(204),
    });
    const confirmSpy = vi.spyOn(window, "confirm");
    await renderApp();
    const section = within(screen.getByRole("region", { name: "Perfiles" }));
    await section.findByText("Texto de ana");

    fireEvent.click(section.getByRole("button", { name: "Borrar" }));
    expect(section.getByText("¿Borrar el perfil ana? Los audios generados no se borran.")).toBeTruthy();
    fireEvent.click(section.getByRole("button", { name: "Cancelar" }));
    expect(section.queryByText(/¿Borrar el perfil ana\?/)).toBeNull();
    expect(callsTo(fetchMock, "DELETE", "/api/profiles/ana")).toHaveLength(0);

    fireEvent.click(section.getByRole("button", { name: "Borrar" }));
    fireEvent.click(section.getByRole("button", { name: "Sí, borrar" }));
    await waitFor(() => expect(callsTo(fetchMock, "DELETE", "/api/profiles/ana")).toHaveLength(1));
    expect(await section.findByText(/Todavía no hay perfiles/)).toBeTruthy();
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it("opens the new profile's transcript for review when the create job finishes", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const running = job({ kind: "create_profile" });
    mockApi({
      "GET /api/jobs/current": reply(200, running),
      "GET /api/jobs/job-1": reply(200, { ...running, status: "done", result: profile("bea") }),
      "GET /api/profiles": [reply(200, [profile("ana")]), reply(200, [profile("ana"), profile("bea")])],
    });
    await renderApp();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1_600);
    });
    const section = within(screen.getByRole("region", { name: "Perfiles" }));
    expect(
      await section.findByText("Revisa que el texto coincida exactamente con lo que se dice en el audio."),
    ).toBeTruthy();
    expect((section.getByLabelText("Transcripción de bea") as HTMLTextAreaElement).value).toBe("Texto de bea");
  });

  it("rejects files over the upload limit before sending", async () => {
    const fetchMock = mockApi();
    await renderApp();
    const section = within(screen.getByRole("region", { name: "Perfiles" }));
    const file = new File(["x"], "big.wav", { type: "audio/wav" });
    Object.defineProperty(file, "size", { value: 201 * 1024 * 1024 });
    fireEvent.change(section.getByLabelText("Nombre"), { target: { value: "ana" } });
    fireEvent.change(section.getByLabelText(/Audio de referencia/), { target: { files: [file] } });
    expect(section.getByRole("alert").textContent).toContain("el máximo es 200 MB");
    fireEvent.click(section.getByRole("button", { name: "Crear perfil" }));
    expect(callsTo(fetchMock, "POST", "/api/profiles")).toHaveLength(0);
  });

  it("saves an edited transcript with success feedback", async () => {
    const fetchMock = mockApi({
      "GET /api/profiles": reply(200, [profile("ana")]),
      "PUT /api/profiles/ana/transcript": reply(200, profile("ana", { ref_text: "Nuevo" })),
    });
    await renderApp();
    const section = within(screen.getByRole("region", { name: "Perfiles" }));
    fireEvent.click(await section.findByRole("button", { name: "Editar transcripción" }));
    fireEvent.change(section.getByLabelText("Transcripción de ana"), { target: { value: "Nuevo" } });
    fireEvent.click(section.getByRole("button", { name: "Guardar" }));
    expect(await section.findByText("Transcripción guardada.")).toBeTruthy();
    expect(callsTo(fetchMock, "PUT", "/api/profiles/ana/transcript")[0]).toBe('{"text":"Nuevo"}');
  });
});

describe("Audios", () => {
  it("shows an empty state", async () => {
    mockApi();
    await renderApp();
    expect(await screen.findByText(/Los audios que generes aparecerán aquí/)).toBeTruthy();
  });

  it("lists audios with encoded URLs and starts a transform", async () => {
    const fetchMock = mockApi({
      "GET /api/audios": reply(200, [
        {
          path: "my dir/ana 1.wav", folder: "my dir", name: "ana 1.wav", size: 1, duration: 4.2,
          modified: "2026-01-01T00:00:00+00:00",
          meta: { profile: "ana", text: "Hola mundo", seed: 7, speaker: "deep" },
        },
      ]),
      "POST /api/transform": reply(202, job({ kind: "transform" })),
    });
    await renderApp();
    const section = within(screen.getByRole("region", { name: "Audios" }));
    expect(await section.findByText("out/my dir/")).toBeTruthy();
    expect(document.querySelector('audio[src="/api/audio-files/my%20dir/ana%201.wav"]')).toBeTruthy();
    const download = section.getByRole("link", { name: "Descargar" });
    expect(download.getAttribute("href")).toBe("/api/audio-files/my%20dir/ana%201.wav?download=1");
    expect(section.getByText("Grave")).toBeTruthy();
    fireEvent.change(section.getByLabelText("Transformación"), { target: { value: "all" } });
    fireEvent.click(section.getByRole("button", { name: "Transformar" }));
    await waitFor(() => expect(callsTo(fetchMock, "POST", "/api/transform")).toHaveLength(1));
    expect(callsTo(fetchMock, "POST", "/api/transform")[0]).toBe('{"path":"my dir/ana 1.wav","speaker":"all"}');
  });
});
