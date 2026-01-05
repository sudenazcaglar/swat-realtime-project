import React, { createContext, useContext, useState, ReactNode } from "react";
import { useSwatRealtimeData } from "../hooks/useSwatRealtimeData";

// useSwatRealtimeData hook'unun döndürdüğü coreState
type RealtimeCoreState = ReturnType<typeof useSwatRealtimeData>;

// Context gerçek zamanlı veriyi ve playback hız kontrolünü sağlıyor.
type SwatRealtimeState = RealtimeCoreState & {
  setPlaybackSpeed: (speed: number) => void;
};

const SwatRealtimeContext = createContext<SwatRealtimeState | undefined>(
  undefined
);

export const SwatRealtimeProvider: React.FC<{ children: ReactNode }> = ({
  children,
}) => {
  // Global playback hızı tek bir yerde
  const [playbackSpeed, setPlaybackSpeed] = useState(0);

  // WebSocket ve replay akışı bu hook içinde tek instance olarak çalışıyor.
  const coreState = useSwatRealtimeData(playbackSpeed);

  const value: SwatRealtimeState = {
    ...coreState,
    setPlaybackSpeed,
  };

  return (
    <SwatRealtimeContext.Provider value={value}>
      {children}
    </SwatRealtimeContext.Provider>
  );
};

// Context'e güvenli erişim sağlayan yardımcı hook
export const useSwatRealtime = (): SwatRealtimeState => {
  const ctx = useContext(SwatRealtimeContext);
  if (!ctx) {
    throw new Error(
      "useSwatRealtime sadece SwatRealtimeProvider içinde kullanılabilir."
    );
  }
  return ctx;
};
