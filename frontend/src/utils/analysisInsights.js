
/* =====================================================
   WEBGIS QUANG TRI
   BO NHAN XET VA PHAN TICH DU LIEU TU DONG
===================================================== */

export function safeNumber(value) {
  if (
    value === null ||
    value === undefined ||
    typeof value === "boolean" ||
    String(value).trim() === ""
  ) {
    return null;
  }

  const number = Number(value);

  return Number.isFinite(number)
    ? number
    : null;
}

export function formatNumber(value, digits = 2) {
  const number = safeNumber(value);

  if (number === null) {
    return "Không có dữ liệu";
  }

  return number.toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatMonth(label) {
  if (!label) return "Không xác định";

  const parts = String(label).split("-");

  if (parts.length === 2) {
    return `tháng ${Number(parts[1])}/${parts[0]}`;
  }

  return String(label);
}

const INDEX_CONFIG = {
  ndvi: {
    name: "NDVI",
    unit: "",
    digits: 3,
    threshold: 0.01,
  },

  lst: {
    name: "Nhiệt độ bề mặt LST",
    unit: "°C",
    digits: 2,
    threshold: 0.5,
  },

  tvdi: {
    name: "TVDI",
    unit: "",
    digits: 3,
    threshold: 0.02,
  },
};

function formatValue(value, config) {
  return [
    formatNumber(value, config.digits),
    config.unit,
  ].filter(Boolean).join(" ");
}

/* =====================================================
   1. PHAN NHOM NDVI
===================================================== */

export function classifyNDVI(value) {
  const v = safeNumber(value);

  if (v === null) {
    return {
      label: "Không có dữ liệu",
      level: "neutral",
      description: "Chưa đủ dữ liệu NDVI để đánh giá.",
    };
  }

  if (v < -1 || v > 1) {
    return {
      label: "Giá trị ngoài phạm vi",
      level: "warning",
      description: "Cần kiểm tra chất lượng dữ liệu NDVI.",
    };
  }

  if (v < 0) {
    return {
      label: "NDVI âm",
      level: "neutral",
      description:
        "Giá trị có thể liên quan đến mặt nước, mây hoặc bề mặt không có thực vật.",
    };
  }

  if (v < 0.2) {
    return {
      label: "Thảm thực vật rất thấp",
      level: "warning",
      description:
        "Tín hiệu thực vật thấp, có thể liên quan đến đất trống hoặc khu vực ít thực vật.",
    };
  }

  if (v < 0.4) {
    return {
      label: "Thảm thực vật thấp",
      level: "warning",
      description:
        "Mức độ xanh của thảm thực vật tương đối thấp.",
    };
  }

  if (v < 0.6) {
    return {
      label: "Thảm thực vật trung bình",
      level: "info",
      description:
        "Khu vực có tín hiệu thực vật ở mức trung bình.",
    };
  }

  return {
    label: "Thảm thực vật cao",
    level: "success",
    description:
      "Tín hiệu thực vật tương đối cao, phản ánh mức độ xanh đáng kể trong khu vực nghiên cứu.",
  };
}

/* =====================================================
   2. PHAN NHOM LST
===================================================== */

export function classifyLST(value) {
  const v = safeNumber(value);

  if (v === null) {
    return {
      label: "Không có dữ liệu",
      level: "neutral",
      description: "Chưa đủ dữ liệu nhiệt độ bề mặt.",
    };
  }

  if (v < 20) {
    return {
      label: "Nhiệt độ bề mặt thấp",
      level: "info",
      description:
        "Nhiệt độ bề mặt nằm trong nhóm thấp theo ngưỡng tham khảo của hệ thống.",
    };
  }

  if (v < 30) {
    return {
      label: "Nhiệt độ bề mặt trung bình",
      level: "info",
      description:
        "Nhiệt độ bề mặt nằm trong nhóm trung bình theo ngưỡng tham khảo.",
    };
  }

  if (v < 35) {
    return {
      label: "Nhiệt độ bề mặt tương đối cao",
      level: "warning",
      description:
        "Nên theo dõi thêm NDVI, TVDI và lượng mưa để đánh giá điều kiện bề mặt.",
    };
  }

  return {
    label: "Nhiệt độ bề mặt cao",
    level: "warning",
    description:
      "Bề mặt có nhiệt độ cao theo ngưỡng tham khảo. Cần kết hợp các chỉ số khác để đánh giá nguy cơ khô hạn.",
  };
}

/* =====================================================
   3. PHAN NHOM TVDI
===================================================== */

export function classifyTVDI(value) {
  const v = safeNumber(value);

  if (v === null) {
    return {
      label: "Không có dữ liệu",
      level: "neutral",
      description: "Chưa đủ dữ liệu TVDI để đánh giá.",
    };
  }

  if (v < 0 || v > 1) {
    return {
      label: "Giá trị ngoài phạm vi",
      level: "warning",
      description: "Cần kiểm tra dữ liệu TVDI.",
    };
  }

  if (v < 0.2) {
    return {
      label: "Rất ẩm",
      level: "success",
      description:
        "Điều kiện bề mặt tương đối ẩm theo chỉ số TVDI.",
    };
  }

  if (v < 0.4) {
    return {
      label: "Ẩm",
      level: "success",
      description:
        "Chỉ số TVDI nằm trong nhóm khô hạn tương đối thấp.",
    };
  }

  if (v < 0.6) {
    return {
      label: "Trung bình",
      level: "info",
      description:
        "Điều kiện khô ẩm tương đối ở mức trung bình. Nên tiếp tục theo dõi diễn biến theo thời gian.",
    };
  }

  if (v < 0.8) {
    return {
      label: "Khô hạn",
      level: "warning",
      description:
        "Chỉ số TVDI phản ánh điều kiện bề mặt tương đối khô. Cần đối chiếu với lượng mưa và dữ liệu thực địa.",
    };
  }

  return {
    label: "Khô hạn cao",
    level: "danger",
    description:
      "Chỉ số TVDI ở mức cao theo ngưỡng tham khảo. Nên ưu tiên kiểm tra điều kiện khô hạn tại khu vực.",
  };
}

/* =====================================================
   4. NHAN XET CHI SO TREN BAN DO WEBGIS
===================================================== */

export function buildIndexInsights(index, statistics) {
  const key = String(index || "").toLowerCase();
  const config = INDEX_CONFIG[key];

  if (!config || !statistics) {
    return [];
  }

  const mean = safeNumber(statistics.mean);
  const min = safeNumber(statistics.min);
  const max = safeNumber(statistics.max);

  if (mean === null) {
    return [{
      title: "Thiếu dữ liệu",
      text: "Chưa có giá trị trung bình hợp lệ để nhận xét.",
      level: "neutral",
    }];
  }

  const classification =
    key === "ndvi"
      ? classifyNDVI(mean)
      : key === "lst"
      ? classifyLST(mean)
      : classifyTVDI(mean);

  const insights = [{
    title: `Đánh giá ${config.name}`,
    text:
      `Giá trị trung bình đạt ${formatValue(mean, config)}. ` +
      `${classification.description}`,
    level: classification.level,
  }];

  if (min !== null && max !== null && max >= min) {
    const range = max - min;

    insights.push({
      title: "Phân bố giá trị",
      text:
        `Giá trị nhỏ nhất là ${formatValue(min, config)}, ` +
        `lớn nhất là ${formatValue(max, config)}. ` +
        `Khoảng biến thiên không gian là ${formatValue(range, config)}. ` +
        "Sự chênh lệch phản ánh tính không đồng nhất của các pixel có dữ liệu trong khu vực nghiên cứu.",
      level: "info",
    });
  }

  if (key === "ndvi") {
    insights.push({
      title: "Lưu ý về thảm thực vật",
      text:
        "NDVI phản ánh mức độ xanh của thực vật, không trực tiếp xác định tỷ lệ che phủ rừng hoặc sức khỏe cây trồng.",
      level: "neutral",
    });
  }

  if (key === "lst") {
    insights.push({
      title: "Lưu ý về nhiệt độ",
      text:
        "LST là nhiệt độ bề mặt đất quan sát từ vệ tinh, không phải nhiệt độ không khí ở độ cao 2 m.",
      level: "neutral",
    });
  }

  if (key === "tvdi") {
    insights.push({
      title: "Lưu ý về hạn hán",
      text:
        "TVDI phản ánh điều kiện khô ẩm tương đối. Cần kết hợp lượng mưa, độ ẩm đất và quan trắc thực tế trước khi kết luận về hạn hán.",
      level: "neutral",
    });
  }

  return insights;
}

/* =====================================================
   5. NHAN XET BIEN DONG THEO THANG
===================================================== */

export function buildMonthlyInsights(index, data) {
  const key = String(index || "").toLowerCase();
  const config = INDEX_CONFIG[key];

  if (!config || !data) return [];

  const monthly = Array.isArray(data)
    ? data
    : data.monthly || [];

  const valid = monthly
    .filter((row) => safeNumber(row.mean) !== null)
    .map((row) => ({
      ...row,
      mean: safeNumber(row.mean),
      label:
        row.label ||
        `${row.year}-${String(row.month).padStart(2, "0")}`,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));

  if (valid.length === 0) {
    return [{
      title: "Thiếu dữ liệu theo tháng",
      text:
        "Không có dữ liệu hợp lệ để đánh giá diễn biến.",
      level: "neutral",
    }];
  }

  const highest = valid.reduce((a, b) =>
    a.mean >= b.mean ? a : b
  );

  const lowest = valid.reduce((a, b) =>
    a.mean <= b.mean ? a : b
  );

  const insights = [{
    title: "Mức độ biến động theo tháng",
    text:
      `${config.name} đạt giá trị trung bình cao nhất vào ` +
      `${formatMonth(highest.label)} ` +
      `(${formatValue(highest.mean, config)}) và thấp nhất vào ` +
      `${formatMonth(lowest.label)} ` +
      `(${formatValue(lowest.mean, config)}).`,
    level: "info",
  }];

  if (valid.length >= 2) {
    const first = valid[0];
    const last = valid[valid.length - 1];
    const change = last.mean - first.mean;

    const direction =
      Math.abs(change) < config.threshold
        ? "thay đổi ít"
        : change > 0
        ? "tăng"
        : "giảm";

    insights.push({
      title: "Diễn biến đầu và cuối kỳ",
      text:
        `So với ${formatMonth(first.label)}, ` +
        `${config.name} tại ${formatMonth(last.label)} ` +
        `${direction}, với chênh lệch tuyệt đối ` +
        `${formatValue(Math.abs(change), config)}. ` +
        "Đây là so sánh hai đầu mút có dữ liệu, không phải kết luận về xu thế dài hạn.",
      level: "info",
    });

    insights.push({
      title: "Biên độ biến động",
      text:
        `Chênh lệch giữa tháng cao nhất và thấp nhất là ` +
        `${formatValue(highest.mean - lowest.mean, config)}.`,
      level: "info",
    });
  }

  const missing = monthly.length - valid.length;

  if (missing > 0) {
    insights.push({
      title: "Cảnh báo chất lượng dữ liệu",
      text:
        `Có ${missing} tháng không có dữ liệu hợp lệ. ` +
        "Các tháng này không được thay bằng giá trị 0.",
      level: "warning",
    });
  }

  if (monthly.some((row) => row.partial_month)) {
    insights.push({
      title: "Khoảng thời gian không trọn tháng",
      text:
        "Một số tháng chỉ chứa dữ liệu trong phần thời gian được chọn. Cần thận trọng khi so sánh với tháng đầy đủ.",
      level: "warning",
    });
  }

  if (key === "tvdi") {
    const highMonths = valid.filter(
      (row) => row.mean >= 0.6 && row.mean <= 1
    );

    if (highMonths.length > 0) {
      insights.push({
        title: "Các tháng cần theo dõi khô hạn",
        text:
          `${highMonths.map((row) =>
            formatMonth(row.label)
          ).join(", ")} có TVDI trung bình từ 0,6 trở lên. ` +
          "Đây là ngưỡng sàng lọc tham khảo, không phải cảnh báo hạn hán chính thức.",
        level: "warning",
      });
    }

    insights.push({
      title: "Giới hạn so sánh TVDI",
      text:
        "Nếu biên khô và biên ẩm được tính riêng cho từng tháng, biến động TVDI chỉ mang tính tương đối giữa các ảnh.",
      level: "neutral",
    });
  }

  return insights;
}

/* =====================================================
   6. NHAN XET PHAN TICH KHI HAU
===================================================== */

export function buildClimateInsights(data) {
  if (!data) return [];

  const monthly = Array.isArray(data)
    ? data
    : data.monthly || [];

  const rows = monthly.map((row) => ({
    ...row,
    label:
      row.label ||
      `${row.year}-${String(row.month).padStart(2, "0")}`,
    temperature: safeNumber(
      row.temperature_c
    ),
    rainfall: safeNumber(
      row.rainfall_mm
    ),
  })).sort((a, b) =>
    a.label.localeCompare(b.label)
  );

  const temperatures = rows.filter(
    (row) => row.temperature !== null
  );

  const rainfall = rows.filter(
    (row) => row.rainfall !== null && row.rainfall >= 0
  );

  const insights = [];

  if (temperatures.length > 0) {
    const hottest = temperatures.reduce((a, b) =>
      a.temperature >= b.temperature ? a : b
    );

    const coolest = temperatures.reduce((a, b) =>
      a.temperature <= b.temperature ? a : b
    );

    insights.push({
      title: "Diễn biến nhiệt độ không khí",
      text:
        `Nhiệt độ trung bình cao nhất vào ` +
        `${formatMonth(hottest.label)}, đạt ` +
        `${formatNumber(hottest.temperature)}°C. ` +
        `Thấp nhất vào ${formatMonth(coolest.label)}, đạt ` +
        `${formatNumber(coolest.temperature)}°C. ` +
        `Biên độ nhiệt giữa hai tháng là ` +
        `${formatNumber(hottest.temperature - coolest.temperature)}°C.`,
      level: "info",
    });

    if (temperatures.length >= 2) {
      const first = temperatures[0];
      const last = temperatures[temperatures.length - 1];

      const delta =
        last.temperature - first.temperature;

      insights.push({
        title: "Thay đổi nhiệt độ trong kỳ",
        text:
          `Nhiệt độ trung bình tháng cuối có dữ liệu ` +
          `${delta >= 0 ? "cao hơn hoặc bằng" : "thấp hơn"} ` +
          `tháng đầu ${formatNumber(Math.abs(delta))}°C. ` +
          "Sự thay đổi có thể phản ánh diễn biến theo mùa.",
        level: "info",
      });
    }

    const hotMonths = temperatures.filter(
      (row) => row.temperature >= 30
    );

    if (hotMonths.length > 0) {
      insights.push({
        title: "Lưu ý nhiệt độ cao",
        text:
          `${hotMonths.map((row) =>
            formatMonth(row.label)
          ).join(", ")} có nhiệt độ không khí trung bình từ 30°C trở lên. ` +
          "Nên theo dõi thêm nhiệt độ cực đại ngày và thông tin khí tượng chính thức.",
        level: "warning",
      });
    }
  }

  if (rainfall.length > 0) {
    const wettest = rainfall.reduce((a, b) =>
      a.rainfall >= b.rainfall ? a : b
    );

    const driest = rainfall.reduce((a, b) =>
      a.rainfall <= b.rainfall ? a : b
    );

    const total = rainfall.reduce(
      (sum, row) => sum + row.rainfall,
      0
    );

    insights.push({
      title: "Diễn biến lượng mưa",
      text:
        `Tổng lượng mưa của các tháng có dữ liệu là ` +
        `${formatNumber(total)} mm. ` +
        `Lượng mưa cao nhất vào ${formatMonth(wettest.label)} ` +
        `(${formatNumber(wettest.rainfall)} mm), ` +
        `thấp nhất vào ${formatMonth(driest.label)} ` +
        `(${formatNumber(driest.rainfall)} mm).`,
      level: "info",
    });

    const heavyMonths = rainfall.filter(
      (row) => row.rainfall >= 300
    );

    if (heavyMonths.length > 0) {
      insights.push({
        title: "Lưu ý lượng mưa lớn",
        text:
          `${heavyMonths.map((row) =>
            formatMonth(row.label)
          ).join(", ")} có tổng lượng mưa từ 300 mm trở lên. ` +
          "Nên kiểm tra phân bố mưa theo ngày và bản tin thủy văn để đánh giá nguy cơ ngập lụt.",
        level: "warning",
      });
    }

    const dryMonths = rainfall.filter((row) => {
      const days = safeNumber(row.days);

      const fullMonthDays = new Date(
        Number(row.year),
        Number(row.month),
        0
      ).getDate();

      return (
        days !== null &&
        days === fullMonthDays &&
        row.rainfall < 30
      );
    });

    if (dryMonths.length > 0) {
      insights.push({
        title: "Lưu ý thiếu mưa",
        text:
          `${dryMonths.map((row) =>
            formatMonth(row.label)
          ).join(", ")} có lượng mưa dưới 30 mm trong tháng đầy đủ. ` +
          "Nên kết hợp TVDI, độ ẩm đất và nhu cầu nước để đánh giá điều kiện khô hạn.",
        level: "warning",
      });
    }
  }

  if (
    temperatures.length < rows.length ||
    rainfall.length < rows.length
  ) {
    insights.push({
      title: "Dữ liệu chưa đầy đủ",
      text:
        "Một số tháng thiếu dữ liệu nhiệt độ hoặc lượng mưa. Kết quả chỉ tổng hợp các giá trị hợp lệ.",
      level: "warning",
    });
  }

  if (insights.length === 0) {
    return [{
      title: "Chưa đủ dữ liệu khí hậu",
      text:
        "Không thể đưa ra nhận xét khi chưa có kết quả phân tích hợp lệ.",
      level: "neutral",
    }];
  }

  insights.push({
    title: "Giới hạn đánh giá",
    text:
      "Các ngưỡng nhiệt độ và lượng mưa là ngưỡng tham khảo của hệ thống, không phải tiêu chuẩn cảnh báo khí tượng chính thức. Cần chuỗi dữ liệu dài hạn để đánh giá biến đổi khí hậu.",
    level: "neutral",
  });

  return insights;
}

/* =====================================================
   7. NHAN XET GIAM SAT HAN HAN
===================================================== */

export function buildDroughtInsights(
  statistics,
  monthlyData
) {
  const insights = buildIndexInsights(
    "tvdi",
    statistics
  );

  if (monthlyData) {
    insights.push(
      ...buildMonthlyInsights(
        "tvdi",
        monthlyData
      )
    );
  }

  return insights;
}

/* =====================================================
   8. NHAN XET TONG QUAN
===================================================== */

export function buildDashboardInsights(data) {
  if (!data) return [];

  const insights = [];

  const ndvi = safeNumber(
    data.ndvi?.mean
  );

  const lst = safeNumber(
    data.lst?.mean
  );

  const tvdi = safeNumber(
    data.tvdi?.mean
  );

  const temperature = safeNumber(
    data.climate?.mean_temperature_c
  );

  const rainfall = safeNumber(
    data.climate?.total_rainfall_mm
  );

  if (ndvi !== null) {
    const result = classifyNDVI(ndvi);

    insights.push({
      title: "Hiện trạng thảm thực vật",
      text:
        `NDVI trung bình đạt ${formatNumber(ndvi, 3)}. ` +
        result.description,
      level: result.level,
    });
  }

  if (lst !== null) {
    const result = classifyLST(lst);

    insights.push({
      title: "Nhiệt độ bề mặt",
      text:
        `LST trung bình đạt ${formatNumber(lst)}°C. ` +
        result.description,
      level: result.level,
    });
  }

  if (tvdi !== null) {
    const result = classifyTVDI(tvdi);

    insights.push({
      title: "Điều kiện khô hạn",
      text:
        `TVDI trung bình đạt ${formatNumber(tvdi, 3)}. ` +
        result.description,
      level: result.level,
    });
  }

  if (temperature !== null) {
    insights.push({
      title: "Nhiệt độ không khí",
      text:
        `Nhiệt độ không khí trung bình trong kỳ đạt ` +
        `${formatNumber(temperature)}°C.`,
      level: "info",
    });
  }

  if (rainfall !== null) {
    insights.push({
      title: "Lượng mưa",
      text:
        `Tổng lượng mưa được hệ thống ghi nhận trong kỳ là ` +
        `${formatNumber(rainfall)} mm. ` +
        "Cần xem biểu đồ theo tháng để đánh giá sự phân bố lượng mưa.",
      level: "info",
    });
  }

  if (
    ndvi !== null &&
    lst !== null &&
    tvdi !== null &&
    ndvi < 0.4 &&
    lst >= 35 &&
    tvdi >= 0.6 &&
    tvdi <= 1
  ) {
    insights.push({
      title: "Cảnh báo môi trường tham khảo",
      text:
        "Các chỉ số tổng hợp đồng thời cho thấy tín hiệu thực vật thấp, nhiệt độ bề mặt cao và điều kiện tương đối khô. Nên kiểm tra bản đồ phân bố và dữ liệu thực địa.",
      level: "danger",
    });
  }

  if (insights.length > 0) {
    insights.push({
      title: "Đánh giá tổng hợp",
      text:
        "Kết quả phản ánh điều kiện môi trường trong khoảng thời gian được chọn. Giá trị trung bình toàn vùng không đại diện cho mọi vị trí và chưa đủ để kết luận về biến đổi khí hậu dài hạn.",
      level: "neutral",
    });
  }

  return insights;
}
