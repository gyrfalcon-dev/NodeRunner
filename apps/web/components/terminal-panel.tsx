"use client";

import { useState } from "react";

interface TerminalPanelProps {
  onSubmit: (input: string) => Promise<void>;
}

export function TerminalPanel({ onSubmit }: TerminalPanelProps) {
  const [value, setValue] = useState('add node "Ship network map" --time 45m --difficulty 1.5');

  return (
    <section className="border-2 border-white/20 bg-panel p-4 shadow-brutal">
      <p className="text-xs uppercase tracking-[0.24em] text-muted">Terminal</p>
      <div className="mt-4 flex flex-col gap-3 md:flex-row">
        <input
          className="w-full border-2 border-white/15 bg-shell px-3 py-3 text-sm text-white outline-none transition focus:border-accent"
          value={value}
          onChange={(event) => setValue(event.target.value)}
        />
        <button
          className="border-2 border-accent px-4 py-3 text-sm uppercase tracking-[0.16em] text-accent transition hover:bg-accent hover:text-shell"
          onClick={() => void onSubmit(value)}
        >
          Execute
        </button>
      </div>
    </section>
  );
}

