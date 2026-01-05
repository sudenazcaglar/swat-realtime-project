import { useEffect, useState } from "react";
import { Layout } from "./components/Layout";
import { Overview } from "./pages/Overview";
import { Control } from "./pages/Control";
import { HeatmapPage } from "./pages/HeatmapPage";
import { NavigationItem } from "./types";
import { SwatRealtimeProvider } from "./context/SwatRealtimeContext.tsx";
import { Logs } from "./pages/Logs";

function App() {
  // Aktif olarak gösterilen sayfa
  const [currentPage, setCurrentPage] = useState<NavigationItem>("overview");

  // Tarayıcı sekmesindeki başlığı aktif sayfaya göre günceller
  useEffect(() => {
    const titles: Record<NavigationItem, string> = {
      overview: "SWaT Digital Twin - Overview",
      control: "SWaT Digital Twin - Control",
      logs: "SWaT Digital Twin - Logs",
      heatmap: "SWaT Digital Twin - Heatmap",
    };

    document.title = titles[currentPage] ?? "SWaT Digital Twin";
  }, [currentPage]);

  // currentPage değerine göre sayfa bileşenini seçer
  const renderPage = () => {
    switch (currentPage) {
      case "overview":
        return <Overview />;

      case "control":
        return <Control />;

      case "logs":
        return <Logs />;

      case "heatmap":
        return <HeatmapPage />;

      default:
        return <Overview />;
    }
  };

  return (
    // SwatRealtimeProvider tüm uygulamaya gerçek zamanlı veri bağlamını sağlar
    <SwatRealtimeProvider>
      <Layout
        currentPage={currentPage}
        onNavigate={setCurrentPage}
      >
        {renderPage()}
      </Layout>
    </SwatRealtimeProvider>
  );
}

export default App;
