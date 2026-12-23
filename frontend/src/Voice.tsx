import { Localized, translate } from "./locale";
﻿import { useState, useRef, useEffect } from "react";
import { api } from "./api";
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
  useEffect(
    () => () => {
      if (ref.current) {
        ref.current.onstop = null;
        ref.current.stream.getTracks().forEach((t) => t.stop());
      }
    },
    [],
  );
  async function record() {
    if (recording) {
      ref.current?.stop();
      return;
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
          preview((await api("workspace/listen", form)).text);
        } catch (e) {
          fail((e as Error).message);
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
      fail("Microphone unavailable. Check permissions or type instead.");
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
  useEffect(() => () => audio.current?.pause(), []);
  return (
    <button
      disabled={status === "Loading…"}
      onClick={async () => {
        if (audio.current && !audio.current.paused) {
          audio.current.pause();
          set("Listen");
          return;
        }
        try {
          set("Loading…");
          const result = await api("workspace/speak", { text, language });
          const player = new Audio("data:audio/wav;base64," + result.audio);
          audio.current = player;
          player.onended = () => set("Listen");
          await player.play();
          set("Stop audio");
        } catch (e) {
          set((e as Error).message);
        }
      }}
    >
      <Localized>{status}</Localized>
    </button>
  );
}
