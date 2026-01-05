import React from 'react';
import { SensorData } from '../../types';

interface TrendChartProps {
  title: string;
  sensors: SensorData[];
  showThreshold?: boolean;
  thresholdValue?: number;
}

export const TrendChart: React.FC<TrendChartProps> = ({
  title,
  sensors,
  showThreshold = false,
  thresholdValue = 0.8
}) => {
  const chartRef = React.useRef<HTMLDivElement>(null);
  const [dimensions, setDimensions] = React.useState({ width: 800, height: 400 });

  React.useEffect(() => {
    // Kartın gerçek ölçüsüne göre boyutlarını günceller 
    const updateDimensions = () => {
      if (chartRef.current) {
        const rect = chartRef.current.getBoundingClientRect();
        setDimensions({
          width: Math.max(600, rect.width - 48), // Account for card padding
          height: Math.max(300, rect.height - 120) // Account for title and legend
        });
      }
    };

    updateDimensions();
    window.addEventListener('resize', updateDimensions);
    return () => window.removeEventListener('resize', updateDimensions);
  }, []);

  // Grafik çizim alanı ve padding hesapları
  const padding = { top: 20, right: 60, bottom: 60, left: 60 };
  const innerWidth = dimensions.width - padding.left - padding.right;
  const innerHeight = dimensions.height - padding.top - padding.bottom;

  const colors = ['#06B6D4', '#F97316', '#10B981', '#8B5CF6', '#F59E0B', '#EF4444'];

  // Son N noktayı gösteren sliding window
  const WINDOW_SIZE = 200;
  const getWindow = <T,>(arr: T[], size: number) => (arr.length <= size ? arr : arr.slice(-size));

  // X ekseni için timestamp formatı
  const formatTs = (ts: number) =>
    new Date(ts).toLocaleTimeString('en-US', {
      hour12: false,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });

  // Y ekseni aralığı
  const allValues = sensors.flatMap(sensor => sensor.trend.map(p => p.value));
  if (showThreshold && thresholdValue) allValues.push(thresholdValue);

  let minValue = 0;
  let maxValue = 1;

  if (allValues.length > 0) {
    const rawMin = Math.min(...allValues);
    const rawMax = Math.max(...allValues);
    const span = rawMax - rawMin || 1;
    const paddingFactor = 0.1; // eksen aralığına görsel boşluk ekler

    minValue = rawMin - span * paddingFactor;
    maxValue = rawMax + span * paddingFactor;
  }

  const range = maxValue - minValue || 1;

  // İlk sensörün zaman bilgisini referans alır
  const baseTrend = getWindow(sensors[0]?.trend ?? [], WINDOW_SIZE);
  const timeLabels = baseTrend.map(p => formatTs(p.ts));

  // SVG path üretimi
  const createSmoothPath = (data: number[]) => {
    if (data.length < 2) return '';
    const denom = Math.max(data.length - 1, 1);

    const points = data.map((value, index) => ({
      x: padding.left + (index / denom) * innerWidth,
      y: padding.top + (1 - (value - minValue) / range) * innerHeight
    }));

    let path = `M ${points[0].x} ${points[0].y}`;

    for (let i = 1; i < points.length; i++) {
      const prev = points[i - 1];
      const curr = points[i];
      const next = points[i + 1];

      const cp1x = prev.x + (curr.x - prev.x) * 0.4;
      const cp1y = prev.y;
      const cp2x = curr.x - (next ? (next.x - curr.x) * 0.4 : 0);
      const cp2y = curr.y;

      path += ` C ${cp1x} ${cp1y}, ${cp2x} ${cp2y}, ${curr.x} ${curr.y}`;
    }

    return path;
  };

  // Çizginin altını doldurmak için area path üretir
  const createAreaPath = (data: number[]) => {
    if (data.length < 2) return '';
    const denom = Math.max(data.length - 1, 1);
    const baseY = padding.top + innerHeight;

    const points = data.map((value, index) => ({
      x: padding.left + (index / denom) * innerWidth,
      y: padding.top + (1 - (value - minValue) / range) * innerHeight
    }));

    const first = points[0];
    const last = points[points.length - 1];

    let path = `M ${first.x} ${baseY}`;
    points.forEach(p => {
      path += ` L ${p.x} ${p.y}`;
    });
    path += ` L ${last.x} ${baseY} Z`;

    return path;
  };

  // Threshold çizgisinin Y koordinatı
  const getThresholdY = () => {
    if (!showThreshold || !thresholdValue) return 0;
    return padding.top + (1 - (thresholdValue - minValue) / range) * innerHeight;
  };

  // Y-axis (sabit sayıda)
  const yTicks = Array.from({ length: 6 }, (_, i) => {
    const value = minValue + (range * i / 5);
    return {
      value,
      y: padding.top + (1 - (value - minValue) / range) * innerHeight
    };
  });

  // X-axis (sabit sayıda)
  const MAX_X_TICKS = 12;
  const labelCount = timeLabels.length;
  const xTickCount = Math.min(MAX_X_TICKS, Math.max(labelCount, 2));

  const xTickIndices = Array.from({ length: xTickCount }, (_, i) => {
    if (labelCount <= 1) return 0;
    const step = (labelCount - 1) / (xTickCount - 1);
    return Math.round(i * step);
  });

  // SVG id'leri için slug
  const titleSlug = title.replace(/\s+/g, '-');

  return (
    <div className="bg-gray-800 rounded-xl border border-gray-700 p-6 h-full flex flex-col">
      <h3 className="text-lg font-semibold text-white mb-4">{title}</h3>

      <div ref={chartRef} className="flex-1 relative bg-gray-900 rounded-lg p-4">
        <svg width={dimensions.width} height={dimensions.height} className="w-full h-full">
          <defs>
            <pattern id={`grid-${titleSlug}`} width="40" height="30" patternUnits="userSpaceOnUse">
              <path d="M 40 0 L 0 0 0 30" fill="none" stroke="#374151" strokeWidth="1" opacity="0.2" />
            </pattern>

            <filter id={`glow-${titleSlug}`}>
              <feGaussianBlur stdDeviation="2" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          <rect x={padding.left} y={padding.top} width={innerWidth} height={innerHeight} fill={`url(#grid-${titleSlug})`} />

          {/* Eksenler */}
          <line x1={padding.left} y1={padding.top} x2={padding.left} y2={padding.top + innerHeight} stroke="#6B7280" strokeWidth="2" />
          <line
            x1={padding.left}
            y1={padding.top + innerHeight}
            x2={padding.left + innerWidth}
            y2={padding.top + innerHeight}
            stroke="#6B7280"
            strokeWidth="2"
          />

          {/* Y ekseni */}
          {yTicks.map((tick, index) => (
            <g key={index}>
              <line x1={padding.left} y1={tick.y} x2={padding.left + innerWidth} y2={tick.y} stroke="#374151" strokeWidth="1" opacity="0.3" />
              <text x={padding.left - 10} y={tick.y + 4} textAnchor="end" fill="#9CA3AF" fontSize="11">
                {tick.value.toFixed(1)}
              </text>
            </g>
          ))}

          {/* X ekseni */}
          {xTickIndices.map((dataIndex, tickPos) => {
            if (dataIndex >= timeLabels.length) return null;
            const x = padding.left + (tickPos / Math.max(xTickCount - 1, 1)) * innerWidth;
            return (
              <text
                key={`${dataIndex}-${tickPos}`}
                x={x}
                y={padding.top + innerHeight + 20}
                textAnchor="middle"
                fill="#9CA3AF"
                fontSize="10"
              >
                {timeLabels[dataIndex]}
              </text>
            );
          })}

          {/* Eksen başlıkları */}
          <text x={padding.left + innerWidth / 2} y={dimensions.height - 10} textAnchor="middle" fill="#9CA3AF" fontSize="12" fontWeight="500">
            Time
          </text>

          <text
            x={15}
            y={padding.top + innerHeight / 2}
            textAnchor="middle"
            fill="#9CA3AF"
            fontSize="12"
            fontWeight="500"
            transform={`rotate(-90 15 ${padding.top + innerHeight / 2})`}
          >
            Value
          </text>

          {showThreshold && (
            <>
              <line
                x1={padding.left}
                y1={getThresholdY()}
                x2={padding.left + innerWidth}
                y2={getThresholdY()}
                stroke="#EF4444"
                strokeWidth="2"
                strokeDasharray="8,4"
                opacity="0.9"
              />
              <text x={padding.left + innerWidth + 10} y={getThresholdY() + 4} fill="#EF4444" fontSize="11" fontWeight="bold">
                {(thresholdValue * 100).toFixed(0)}%
              </text>
            </>
          )}

          {/* Sensör çizgileri */}
          {sensors.map((sensor, index) => {
            const color = colors[index % colors.length];

            const windowTrendPoints = getWindow(sensor.trend, WINDOW_SIZE);
            const windowTrend = windowTrendPoints.map(p => p.value);

            const linePath = createSmoothPath(windowTrend);
            const areaPath = createAreaPath(windowTrend);

            return (
              <g key={sensor.id}>
                <path d={areaPath} fill={color} opacity="0.12" />

                <path
                  d={linePath}
                  fill="none"
                  stroke={color}
                  strokeWidth="3"
                  filter={`url(#glow-${titleSlug})`}
                  className="transition-all duration-300"
                />

                {windowTrend.map((value, pointIndex) => {
                  const denom = Math.max(windowTrend.length - 1, 1);
                  const x = padding.left + (pointIndex / denom) * innerWidth;
                  const y = padding.top + (1 - (value - minValue) / range) * innerHeight;

                  return (
                    <circle
                      key={pointIndex}
                      cx={x}
                      cy={y}
                      r="4"
                      fill={color}
                      stroke="#1F2937"
                      strokeWidth="2"
                      className="opacity-0 hover:opacity-100 transition-opacity duration-200"
                    >
                      <title>{`${sensor.name}: ${value.toFixed(2)} ${sensor.unit}`}</title>
                    </circle>
                  );
                })}

                {/* Son değer vurgusu */}
                {sensor.trend.length > 0 && (
                  <g>
                    <circle
                      cx={padding.left + innerWidth}
                      cy={padding.top + (1 - (sensor.value - minValue) / range) * innerHeight}
                      r="5"
                      fill={color}
                      stroke="#1F2937"
                      strokeWidth="2"
                      className="animate-pulse"
                    />

                    <g
                      transform={`translate(${padding.left + innerWidth + 15}, ${
                        padding.top + (1 - (sensor.value - minValue) / range) * innerHeight - 10
                      })`}
                    >
                      <rect x="-25" y="-12" width="50" height="24" fill="#1F2937" stroke={color} strokeWidth="1" rx="4" opacity="0.95" />
                      <text x="0" y="4" textAnchor="middle" fill={color} fontSize="11" fontWeight="bold">
                        {sensor.value.toFixed(1)}
                      </text>
                    </g>
                  </g>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Lejant */}
      <div className="flex flex-wrap gap-4 mt-4">
        {sensors.map((sensor, index) => (
          <div key={sensor.id} className="flex items-center space-x-2">
            <div className="w-3 h-3 rounded-full" style={{ backgroundColor: colors[index % colors.length] }} />
            <span className="text-sm text-gray-300">{sensor.name}</span>
          </div>
        ))}
        {showThreshold && (
          <div className="flex items-center space-x-2">
            <div className="w-3 h-0.5 bg-red-500 border-dashed" style={{ borderTop: '2px dashed #EF4444' }} />
            <span className="text-sm text-gray-300">Threshold</span>
          </div>
        )}
      </div>
    </div>
  );
};
