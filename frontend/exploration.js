/* ===========================================================
   1️⃣ Upload CSV → send to backend
=========================================================== */
document.getElementById("csv-upload").addEventListener("change", async function() {
    const file = this.files[0];
    if (!file) return;

    let formData = new FormData();
    formData.append("file", file);

    const res = await fetch("http://127.0.0.1:5001/api/upload_csv", {
        method: "POST",
        body: formData
    });

    await res.json();
    alert("CSV uploaded successfully!");

    loadPlayers();
    loadGlobalStats();
    loadHeatmap();
    loadPassNetwork();
    loadPossessionPlots();
});

/* ===========================================================
   2️⃣ Load players for dropdown
=========================================================== */
async function loadPlayers() {
    const res = await fetch("http://127.0.0.1:5001/api/exploration_players");
    const players = await res.json();

    const playerSel = document.getElementById("player-select");
    playerSel.innerHTML = "";

    players.forEach(p => {
        playerSel.innerHTML += `<option value="${p}">${p}</option>`;
    });

    playerSel.dispatchEvent(new Event("change"));
}


/* ===========================================================
   3️⃣ Team Heatmap
=========================================================== */
async function loadHeatmap() {
    try {
        const res = await fetch("http://127.0.0.1:5001/api/exploration_team_heatmap_base64");
        const data = await res.json();

        if (!data.img_base64) return;

        const heatmapImg = document.getElementById("team-heatmap-img");
        heatmapImg.src = "data:image/png;base64," + data.img_base64;

        // 设置固定显示大小，确保图片可见
        heatmapImg.style.width = "100%";
        heatmapImg.style.height = "300px";
        heatmapImg.style.objectFit = "contain";
        heatmapImg.style.border = "1px solid #ccc";
        heatmapImg.style.borderRadius = "8px";
        heatmapImg.style.background = "#fff";

    } catch (err) {
        console.error("❌ Failed to load team heatmap:", err);
    }
}


// ------------------------------------------------------------
// 通用绘图函数：单 Y 轴
// ------------------------------------------------------------
function drawBarChart(containerId, labels, data, title, yAxisName) {
    const chartDom = document.getElementById(containerId);
    const chart = echarts.init(chartDom);

    const option = {
        title: { text: title, left: 'center' },
        tooltip: { trigger: 'axis' },
        xAxis: { type: 'category', data: labels, axisLabel: { rotate: 30 } },
        yAxis: { type: 'value', name: yAxisName },
        series: [{ type: 'bar', data: data }]
    };

    chart.setOption(option);
}
/* ===========================================================
   4️⃣ Global Pass Stats
=========================================================== */
async function loadGlobalStats() {
    const res = await fetch("http://127.0.0.1:5001/api/exploration_pass_summary_global");
    const data = await res.json();

    drawBarChart("global-pass-count",
        data.throw_type,
        data.count,
        "Global Throw Counts",
        "count"
    );

    drawBarChart("global-pass-success",
        data.throw_type,
        data.success_rate.map(v => v * 100),
        "Global Success Rate",
        "%"
    );
}


/* ===========================================================
   5️⃣ Pass Stats by Player
=========================================================== */
document.getElementById("player-select").addEventListener("change", async function() {
    const player = this.value;

    const res = await fetch(
        `http://127.0.0.1:5001/api/exploration_pass_summary_by_player?player=${encodeURIComponent(player)}`
    );

    const data = await res.json();

    drawBarChart("player-pass-count",
        data.throw_type,
        data.count,
        `${player} - Throw Count`,
        "count"
    );

    drawBarChart("player-pass-success",
        data.throw_type,
        data.success_rate.map(v => v * 100),
        `${player} - Success Rate`,
        "%"
    );
});


/* ===========================================================
   6️⃣ Pass Network（最新版）
=========================================================== */
async function loadPassNetwork() {
    try {
        const res = await fetch("http://127.0.0.1:5001/api/exploration_pass_network");
        const data = await res.json();

        if (!data.nodes || !data.links) {
            console.error("❌ pass network API invalid:", data);
            return;
        }

        drawPassNetwork("pass-network", data.nodes, data.links);

    } catch (err) {
        console.error("❌ Failed to load pass network:", err);
    }
}


function drawPassNetwork(containerId, nodes, links) {
    if (!nodes || !links) return;

    const container = d3.select(`#${containerId}`);
    container.selectAll("*").remove();

    // 设置最大尺寸，防止太大
    const maxWidth = 800;
    const maxHeight = 600;
    const width = Math.min(container.node().clientWidth, maxWidth);
    const height = Math.min(container.node().clientHeight, maxHeight);

    const svg = container.append("svg")
        .attr("width", width)
        .attr("height", height);

    // 节点大小和边宽缩放
    const nodeSizeScale = d3.scaleSqrt()
        .domain([0, d3.max(nodes, d => d.count)])
        .range([4, 15]);  // 缩小最大半径

    const linkWidthScale = d3.scaleLinear()
        .domain([0, d3.max(links, d => d.count)])
        .range([0.5, 5]);  // 缩小最大宽度

    // 根据节点数量调整力导向参数
    const linkDistance = Math.max(50, 200 - nodes.length);  // 节点多就缩小距离
    const chargeStrength = -100;  // 排斥力适中

    const simulation = d3.forceSimulation(nodes)
        .force("link", d3.forceLink(links).id(d => d.id).distance(linkDistance))
        .force("charge", d3.forceManyBody().strength(chargeStrength))
        .force("center", d3.forceCenter(width / 2, height / 2));

    const link = svg.append("g")
        .selectAll("line")
        .data(links)
        .enter()
        .append("line")
        .attr("stroke", "#999")
        .attr("stroke-opacity", 0.6)
        .attr("stroke-width", d => linkWidthScale(d.count));

    const node = svg.append("g")
        .selectAll("circle")
        .data(nodes)
        .enter()
        .append("circle")
        .attr("r", d => nodeSizeScale(d.count))
        .attr("fill", "#1f77b4")
        .call(drag(simulation));

    const labels = svg.append("g")
        .selectAll("text")
        .data(nodes)
        .enter()
        .append("text")
        .text(d => d.id)
        .attr("font-size", 10)
        .attr("text-anchor", "middle")
        .attr("dy", -10);

    node.on("click", function(event, d) {
        const player = d.id;
        node.attr("fill", n => n.id === player ? "#ff5722" : "#bbb");
        link.attr("stroke", l =>
            (l.source.id === player || l.target.id === player) ? "#ff5722" : "#ccc"
        );
        labels.attr("fill", n => n.id === player ? "#ff5722" : "#444");
    });

    simulation.on("tick", () => {
        link.attr("x1", d => d.source.x)
            .attr("y1", d => d.source.y)
            .attr("x2", d => d.target.x)
            .attr("y2", d => d.target.y);

        node.attr("cx", d => d.x)
            .attr("cy", d => d.y);

        labels.attr("x", d => d.x)
            .attr("y", d => d.y - nodeSizeScale(d.count) - 5);
    });

    function drag(simulation) {
        return d3.drag()
            .on("start", event => {
                if (!event.active) simulation.alphaTarget(0.3).restart();
                event.subject.fx = event.subject.x;
                event.subject.fy = event.subject.y;
            })
            .on("drag", event => {
                event.subject.fx = event.x;
                event.subject.fy = event.y;
            })
            .on("end", event => {
                if (!event.active) simulation.alphaTarget(0);
                event.subject.fx = null;
                event.subject.fy = null;
            });
    }
}

/* ===========================================================
   7️⃣ Possession Trajectory Plots
=========================================================== */
async function loadPossessionPlots() {
    try {
        const res = await fetch("http://127.0.0.1:5001/api/exploration_possession_plots");
        const data = await res.json();

        if (!data.img_list || data.img_list.length === 0) return;

        renderPossessionPlots(data.img_list);

    } catch (err) {
        console.error("❌ Failed to load possession plots:", err);
    }
}

function renderPossessionPlots(imgList) {
    const container = document.getElementById("possession-plots");

    // 只清空 possession container 内部，不 touch heatmap
    container.innerHTML = "";

    imgList.forEach((base64, idx) => {
        const img = document.createElement("img");
        img.src = "data:image/png;base64," + base64;
        img.alt = `Possession ${idx + 1}`;

        // 设置尺寸和样式
        img.style.width = "260px";
        img.style.height = "500px";
        img.style.objectFit = "contain";
        img.style.margin = "5px";
        img.style.border = "1px solid #ccc";
        img.style.borderRadius = "8px";
        img.style.background = "#fff";

        container.appendChild(img);
    });
}

/* ===========================================================
   7️⃣ Possession Trajectory Plots
=========================================================== */
async function loadPossessionPlots() {
    try {
        const res = await fetch("http://127.0.0.1:5001/api/exploration_possession_plots");
        const data = await res.json();

        if (!data.img_list || data.img_list.length === 0) return;

        renderPossessionPlots(data.img_list);

    } catch (err) {
        console.error("❌ Failed to load possession plots:", err);
    }
}

function renderPossessionPlots(imgList) {
    const container = document.getElementById("possession-plots");

    // 清空旧内容
    container.innerHTML = "";

    imgList.forEach((posseion_base64, idx) => {
        const img = document.createElement("img");
        img.src = "data:image/png;base64," + posseion_base64;
        img.alt = `Possession ${idx+1}`;
        img.style.width = "200px";   // 每张图片宽度可自定义
        img.style.height = "auto";
        img.style.border = "1px solid #ccc";
        img.style.borderRadius = "5px";
        img.style.objectFit = "contain";
        container.appendChild(img);
    });
}


/* ===========================================================
   8️⃣ Init
=========================================================== */
document.addEventListener("DOMContentLoaded", function () {
    loadPlayers();
    loadGlobalStats();
    loadHeatmap();
    loadPassNetwork();
    loadPossessionPlots();
});
