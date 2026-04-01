import { create } from "zustand";

interface ShellState {
  selectedNodeId: number | null;
  appMessage: string;
  setSelectedNodeId: (nodeId: number | null) => void;
  setAppMessage: (message: string) => void;
}

export const useShellStore = create<ShellState>((set) => ({
  selectedNodeId: null,
  appMessage: "Start with one goal and turn it into a clear board.",
  setSelectedNodeId: (selectedNodeId) => set({ selectedNodeId }),
  setAppMessage: (appMessage) => set({ appMessage }),
}));
