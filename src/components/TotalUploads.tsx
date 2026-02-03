"use client";
import { useEffect, useState } from "react";
import axios from "axios";

type Props = {
  type: "today" | "week" | "month";
  dataset?: string; // pass selected dataset
  refreshKey?: number; // increment after upload
};

export default function TotalUploads({ type, dataset, refreshKey }: Props) {
  const displayText = {
    today: "Today's Uploads",
    week: "Weekly Uploads",
    month: "Monthly Uploads",
  };

  const [count, setCount] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    setLoading(true);

    const url = dataset
      ? `http://localhost:8000/stats/uploads?dataset=${encodeURIComponent(dataset)}`
      : `http://localhost:8000/stats/uploads`;

    axios
      .get(url)
      .then((res) => {
        setCount(res.data[type] ?? 0);
      })
      .catch((err) => {
        console.error("Stats API error:", err);
        setCount(0);
      })
      .finally(() => setLoading(false));
  }, [type, dataset, refreshKey]);

  return (
    <div className="bg-white rounded-2xl p-5 shadow-xl border border-gray-100 transition-all hover:shadow-2xl w-full">
      <h3 className="text-sm font-semibold text-gray-500 mb-1">
        {displayText[type]}
      </h3>
      <p className="text-3xl font-bold text-gray-900">
        {loading ? "..." : count}
      </p>
    </div>
  );
}
