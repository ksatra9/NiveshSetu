import { Localized, translate } from "./locale";
﻿import { useState, useRef, useEffect } from "react";
import { api } from "./api";
const speechLocale = (language: string) => language === "hinglish" ? "hi-IN" : language + "-IN";
type Recognition = {
  lang: string; continuous: boolean; interimResults: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null; start: () => void; stop: () => void; abort: () => void;
};
type SpeechWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
export function Voice({
  language,
  preview,
  fail,
}: {
  language: string;
  preview: (v: string) => void;
  fail: (v: string) => void;
}) {
  const [recording, set] = useState(false),
    [waiting, wait] = useState(false);
  const ref = useRef<MediaRecorder | null>(null);
  const recognition = useRef<Recognition | null>(null);
  useEffect(
    () => () => {
      recognition.current?.abort();
      if (ref.current) {
        ref.current.onstop = null;
        ref.current.stream.getTracks().forEach((t) => t.stop());
      }
    },
    [],
  );
  function browserRecord() {
    const Constructor = (window as SpeechWindow).SpeechRecognition || (window as SpeechWindow).webkitSpeechRecognition;
    if (!Constructor) { fail("Voice input unavailable in this browser. Type your question instead."); return; }
    try {
      const r = new Constructor();
      recognition.current = r;
      r.lang = speechLocale(language);
      r.continuous = false;
      r.interimResults = false;
      r.onresult = e => {
        const text = Array.from(e.results).map(x => x[0].transcript).join(" ");
        if (text) preview(text);
      };
      r.onerror = () => fail("Microphone unavailable. Check permissions or type instead.");
      r.onend = () => { recognition.current = null; set(false); };
      r.start();
      set(true);
    } catch { fail("Microphone unavailable. Check permissions or type instead."); }
  }
  async function record() {
    if (recording) {
      if (recognition.current) recognition.current.stop();
      else if (ref.current?.state === "recording") ref.current.stop();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      browserRecord(); return;
    }
    let stream: MediaStream | undefined;
    try {
      wait(true);
      const mime = ["audio/webm", "audio/mp4", "audio/ogg"].find((t) =>
        MediaRecorder.isTypeSupported(t),
      );
      if (!mime) throw Error();
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream, { mimeType: mime });
      ref.current = recorder;
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = async () => {
        recorder.stream.getTracks().forEach((t) => t.stop());
        set(false);
        wait(true);
        const form = new FormData();
        form.append("language", language);
        form.append(
          "file",
          new Blob(chunks, { type: mime }),
          "speech." + mime.split("/")[1],
        );
        try {
          const result = await api("workspace/listen", form);
          if (!result.text) throw Error("Empty transcription");
          preview(result.text);
        } catch (e) {
          browserRecord();
        } finally {
          wait(false);
        }
      };
      recorder.start();
      set(true);
      setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, 30000);
    } catch {
      stream?.getTracks().forEach((t) => t.stop());
      browserRecord();
    } finally {
      wait(false);
    }
  }
  return (
    <button disabled={waiting} onClick={record}>
      <Localized>{recording ? "Stop recording" : waiting ? "Please wait…" : "Record voice"}</Localized>
    </button>
  );
}
export function Playback({
  language,
  text,
}: {
  language: string;
  text: string;
}) {
  const [status, set] = useState("Listen");
  const audio = useRef<HTMLAudioElement | null>(null);
  useEffect(() => () => { audio.current?.pause(); window.speechSynthesis?.cancel(); }, []);
  return (
    <button
      disabled={status === "Loading…"}
      onClick={async () => {
        if (audio.current && !audio.current.paused) {
          audio.current.pause();
          set("Listen");
          return;
        }
        if (status === "Stop audio") {
          window.speechSynthesis?.cancel(); set("Listen"); return;
        }
        try {
          set("Loading…");
          const result = await api("workspace/speak", { text, language });
          const player = new Audio("data:audio/wav;base64," + result.audio);
          audio.current = player;
          player.onended = () => set("Listen");
          await player.play();
          set("Stop audio");
        } catch {
          if (!window.speechSynthesis || typeof SpeechSynthesisUtterance === "undefined") {
            set("Audio unavailable"); return;
          }
          const utterance = new SpeechSynthesisUtterance(text);
          utterance.lang = speechLocale(language);
          utterance.onend = () => set("Listen");
          utterance.onerror = () => set("Audio unavailable");
          window.speechSynthesis.speak(utterance);
          set("Stop audio");
        }
      }}
    >
      <Localized>{status}</Localized>
    </button>
  );
}
