import { useSwatRealtime } from "../context/SwatRealtimeContext";
import { TrendChart } from "../components/Dashboard/TrendChart";

interface OverviewProps {
  onTimeLabelChange?: (label: string | undefined) => void;
}

export const Overview: React.FC<OverviewProps> = () => {
  // Artık global context'ten alıyoruz
  const { sensors } = useSwatRealtime();

  // Grafikler için sensör grupları (P1–P6)
  const pickSensors = (ids: string[]) =>
    sensors.filter((s) => ids.includes(s.id));

  // P1 – Raw Water
  const p1Sensors = pickSensors(["fit101", "lit101"]);

  // P2 – Chemical Dosing
  const p2Sensors = pickSensors(["ait201", "fit201", "ait203"]);

  // P3 – Ultrafiltration
  const p3Sensors = pickSensors(["fit301", "dpit301", "lit301"]);

  // P4 – Dechlorination / RO Feed Tank
  const p4Sensors = pickSensors(["ait401", "ait402", "lit401"]);

  // P5 – Reverse Osmosis (fixed set)
  const p5Sensors = pickSensors(["ait503", "ait504", "pit502"]);

  // P6 – Backwash
  const p6Sensors = pickSensors(["fit601"]);

  // Anomaly
  const anomalySensors = pickSensors(["anomaly_score"]);

  return (
    <div className="space-y-6">
      {/* Charts Row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <TrendChart
          title="P1 – Raw Water (FIT101 & LIT101)"
          sensors={p1Sensors}
        />
        <TrendChart
          title="P2 – Chemical Dosing (AIT201, FIT201, AIT203)"
          sensors={p2Sensors}
        />
        <TrendChart
          title="P3 – Ultrafiltration (FIT301, DPIT301, LIT301)"
          sensors={p3Sensors}
        />
        <TrendChart
          title="P4 – Dechlorination (AIT401, AIT402, LIT401)"
          sensors={p4Sensors}
        />
        <TrendChart
          title="P5 – Reverse Osmosis (AIT503, AIT504, PIT502)"
          sensors={p5Sensors}
        />
        <TrendChart title="P6 – Backwash (FIT601)" sensors={p6Sensors} />
      </div>

      {/* Anomaly Chart */}
      <div className="grid grid-cols-1 gap-6">
        <TrendChart
          title="Anomaly Score"
          sensors={anomalySensors}
          showThreshold={false}
        />
      </div>
    </div>
  );
};
