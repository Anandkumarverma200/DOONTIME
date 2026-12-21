import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js'
import { Line } from 'react-chartjs-2'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend, Filler)

const options = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { intersect: false, mode: 'index' },
  plugins: {
    legend: {
      position: 'bottom',
      labels: { color: '#91a0b4', usePointStyle: true, boxWidth: 7, padding: 18 },
    },
    tooltip: {
      backgroundColor: '#111820',
      borderColor: '#263341',
      borderWidth: 1,
      titleColor: '#eef3f8',
      bodyColor: '#aab6c5',
    },
  },
  scales: {
    x: {
      grid: { color: 'rgba(116, 135, 157, 0.1)' },
      ticks: { color: '#738297', maxRotation: 0, autoSkip: true },
      border: { display: false },
    },
    y: {
      grid: { color: 'rgba(116, 135, 157, 0.12)' },
      ticks: { color: '#738297' },
      border: { display: false },
    },
  },
}

export default function TemperatureChart({ readings, machineLabels }) {
  const data = {
    labels: machineLabels,
    datasets: [
      {
        label: 'Air temperature (K)',
        data: readings.map((reading) => reading.air_temperature_k),
        borderColor: '#35a7ff',
        backgroundColor: 'rgba(53, 167, 255, 0.1)',
        pointBackgroundColor: '#35a7ff',
        pointRadius: 3,
        tension: 0.35,
        fill: true,
      },
      {
        label: 'Process temperature (K)',
        data: readings.map((reading) => reading.process_temperature_k),
        borderColor: '#b28cff',
        backgroundColor: 'rgba(178, 140, 255, 0.08)',
        pointBackgroundColor: '#b28cff',
        pointRadius: 3,
        tension: 0.35,
      },
    ],
  }
  return <Line data={data} options={options} />
}
