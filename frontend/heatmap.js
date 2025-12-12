const nx = 10, ny = 18;
const fieldWidth = 200, fieldHeight = 450;
const dx = fieldWidth / nx;
const dy = fieldHeight / ny;

// 边界和分区线
const boundaryLines = [
  {x0:0,y0:0,x1:fieldWidth,y1:0},
  {x0:0,y0:fieldHeight,x1:fieldWidth,y1:fieldHeight},
  {x0:0,y0:0,x1:0,y1:fieldHeight},
  {x0:fieldWidth,y0:0,x1:fieldWidth,y1:fieldHeight},
  {x0:0,y0:75,x1:fieldWidth,y1:75},
  {x0:0,y0:375,x1:fieldWidth,y1:375}
];

// --- 绘制热力图函数 ---
function drawHeatmap(divId, matrix, title, highlightBin=null, zRange=null) {
  const zData = matrix.slice().reverse();
  
  let zmin = 0, zmax = 1;
  if (zRange) {
    zmin = zRange[0];
    zmax = zRange[1];
  } else {
    const allValues = matrix.flat().filter(v => v !== null);
    if (allValues.length > 0) zmax = Math.max(...allValues);
  }

  const data = [{
    z: zData,
    x: Array.from({length:nx}, (_,i)=>i*dx+dx/2),
    y: Array.from({length:ny}, (_,i)=>i*dy+dy/2),
    type:'heatmap',
    colorscale:'Viridis',
    zmin: zmin,
    zmax: zmax,
    showscale:true
  }];

  const layout = {
    title: title,
    xaxis:{
      showgrid:false,
      zeroline:false,
      showticklabels:false,
      range:[0, fieldWidth]
    },
    yaxis:{
      showgrid:false,
      zeroline:false,
      showticklabels:false,
      range:[0, fieldHeight],
      scaleanchor:"x"
    },
    shapes: boundaryLines.map(l=>({
      type:'line',
      x0:l.x0, y0:l.y0, x1:l.x1, y1:l.y1,
      line:{color:'gray', width:1, dash:'dash'}
    }))
  };

  if (highlightBin) {
    layout.shapes.push({
      type:'rect',
      x0: highlightBin[0]*dx,
      y0: highlightBin[1]*dy,
      x1: (highlightBin[0]+1)*dx,
      y1: (highlightBin[1]+1)*dy,
      line:{color:'red', width:3},
      fillcolor:'rgba(0,0,0,0)'
    });
  }

  Plotly.newPlot(divId, data, layout, {displayModeBar:false});
}

// --- 第一组分析：传盘次数（前面显示） ---
fetch('http://127.0.0.1:5001/api/left_heatmap')
  .then(res=>res.json())
  .then(leftData=>{
    drawHeatmap('score-heatmap-2', leftData.matrix, 'Scoring Probability');

    const scoreDiv2 = document.getElementById('score-heatmap-2');
    scoreDiv2.on('plotly_click', function(clickData){
      const clickX = clickData.points[0].x;
      const clickY = clickData.points[0].y;
      const x_bin = Math.floor(clickX/dx);
      const y_bin = Math.floor(clickY/dy);

      fetch(`http://127.0.0.1:5001/api/right_count_heatmap?x_bin=${x_bin}&y_bin=${y_bin}`)
        .then(res=>res.json())
        .then(rightData=>{
          const allValues = rightData.matrix.flat().filter(v=>v!==null);
          const maxCount = allValues.length > 0 ? Math.max(...allValues) : 1;
          drawHeatmap('count-heatmap-2', rightData.matrix, `Pass Count from (${x_bin},${y_bin})`, [x_bin, y_bin], [0,maxCount]);
        });
    });
  });

// --- 第二组分析：成功率 ---
fetch('http://127.0.0.1:5001/api/left_heatmap')
  .then(res=>res.json())
  .then(leftData=>{
    drawHeatmap('score-heatmap-1', leftData.matrix, 'Scoring Probability');

    const scoreDiv1 = document.getElementById('score-heatmap-1');
    scoreDiv1.on('plotly_click', function(clickData){
      const clickX = clickData.points[0].x;
      const clickY = clickData.points[0].y;
      const x_bin = Math.floor(clickX/dx);
      const y_bin = Math.floor(clickY/dy);

      fetch(`http://127.0.0.1:5001/api/right_heatmap?x_bin=${x_bin}&y_bin=${y_bin}`)
        .then(res=>res.json())
        .then(rightData=>{
          drawHeatmap('completion-heatmap-1', rightData.matrix, `Completion Probability from (${x_bin},${y_bin})`, [x_bin, y_bin]);
        });
    });
  });
// --- 第三组分析：EPO ---
fetch('http://127.0.0.1:5001/api/left_heatmap')
  .then(res => res.json())
  .then(leftData => {
    drawHeatmap('score-heatmap-3', leftData.matrix, 'Scoring Probability');

    const scoreDiv3 = document.getElementById('score-heatmap-3');
    scoreDiv3.on('plotly_click', function(clickData){
      const clickX = clickData.points[0].x;
      const clickY = clickData.points[0].y;
      const x_bin = Math.floor(clickX/dx);
      const y_bin = Math.floor(clickY/dy);

      fetch(`http://127.0.0.1:5001/api/right_epo_heatmap?x_bin=${x_bin}&y_bin=${y_bin}`)
        .then(res => res.json())
        .then(epoData => {
          // 自动根据 EPO 最大值设置 zmax
          const allValues = epoData.matrix.flat().filter(v => v !== null);
          const maxValue = allValues.length > 0 ? Math.max(...allValues) : 1;

          drawHeatmap('epo-heatmap-3', epoData.matrix, `EPO from (${x_bin},${y_bin})`, [x_bin, y_bin], [0, maxValue]);
        });
    });
  });
// ===============================
// 分析四：各队平均传盘距离 Bar Plot
// ===============================

fetch('http://127.0.0.1:5001/api/team_avg_distance')
  .then(res => res.json())
  .then(data => {

    const trace = {
      x: data.team,
      y: data.avg_distance,
      type: 'bar',
      hovertemplate: 
        '<b>%{x}</b><br>' +
        'Average Pass Distance: %{y} m<extra></extra>',
    };

    const layout = {
      margin: { t: 40, l: 50, r: 20, b: 120 },
      xaxis: {
        title: "Team",
        tickangle: -45,
        automargin: true
      },
      yaxis: { title: "Average Throw Distance (m)" },
      title: "Average Throw Distance by Team",
    };

    Plotly.newPlot("team-distance-plot", [trace], layout);
  });



// 异步加载队伍列表到两个选择框
async function loadTeamList() {
    try {
        const response = await fetch("http://127.0.0.1:5001/api/team_list");
        const teams = await response.json();

        const leftSelect = document.getElementById("team-select-left");
        const rightSelect = document.getElementById("team-select-right");

        teams.forEach(team => {
            const optionLeft = document.createElement("option");
            optionLeft.value = team;
            optionLeft.textContent = team;
            leftSelect.appendChild(optionLeft);

            const optionRight = document.createElement("option");
            optionRight.value = team;
            optionRight.textContent = team;
            rightSelect.appendChild(optionRight);
        });
    } catch (err) {
        console.error("Failed to load team list:", err);
    }
}

loadTeamList();

// 队伍选择事件 - 左侧
document.getElementById("team-select-left").addEventListener("change", async function() {
    const team = this.value;
    const img = document.getElementById("team-heatmap-left");

    if (!team) {
        img.src = "";
        return;
    }

    try {
        const res = await fetch(`http://127.0.0.1:5001/api/team_heatmap_base64?team=${team}`);
        const data = await res.json();
        img.src = "data:image/png;base64," + data.img_base64;
    } catch (err) {
        console.error("Failed to load left team heatmap:", err);
    }
});

// 队伍选择事件 - 右侧
document.getElementById("team-select-right").addEventListener("change", async function() {
    const team = this.value;
    const img = document.getElementById("team-heatmap-right");

    if (!team) {
        img.src = "";
        return;
    }

    try {
        const res = await fetch(`http://127.0.0.1:5001/api/team_heatmap_base64?team=${team}`);
        const data = await res.json();
        img.src = "data:image/png;base64," + data.img_base64;
    } catch (err) {
        console.error("Failed to load right team heatmap:", err);
    }
});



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

// ------------------------------------------------------------
// 1. 全局传盘统计
// ------------------------------------------------------------
fetch('http://127.0.0.1:5001/api/overall_throw_stats')
    .then(res => res.json())
    .then(data => {
        drawBarChart('global-pass-count', data.throw_type, data.count, 'overall throwing counts', 'counts');
        drawBarChart('global-pass-success', data.throw_type, data.success_rate.map(v => v*100), 'overall throwing completion rate', 'completion rate %');
    });

async function loadTeamComparison() {
    const teams = await fetch("http://127.0.0.1:5001/api/team_list").then(res => res.json());

    const leftTeamSelects = [ "team-select-pass-left", "player-team-select-left" ];
    const rightTeamSelects = [ "team-select-pass-right", "player-team-select-right" ];

    leftTeamSelects.forEach(id => {
        const sel = document.getElementById(id);
        teams.forEach(t => {
            const option = document.createElement("option");
            option.value = t;
            option.textContent = t;
            sel.appendChild(option);
        });
    });

    rightTeamSelects.forEach(id => {
        const sel = document.getElementById(id);
        teams.forEach(t => {
            const option = document.createElement("option");
            option.value = t;
            option.textContent = t;
            sel.appendChild(option);
        });
    });
}

loadTeamComparison();

// --------------------------------------------
// Team Pass Stats - Left
document.getElementById("team-select-pass-left").addEventListener("change", async function() {
    const team = this.value;
    const countDiv = "team-pass-count-left";
    const successDiv = "team-pass-success-left";

    if (!team) return;

    const data = await fetch(`http://127.0.0.1:5001/api/pass_summary_by_team?team=${team}`).then(res => res.json());
    drawBarChart(countDiv, data.throw_type, data.count, `${team} throwing counts`, 'counts');
    drawBarChart(successDiv, data.throw_type, data.success_rate.map(v => v*100), `${team} throwing completion rate`, 'completion rate %');
});

// Team Pass Stats - Right
document.getElementById("team-select-pass-right").addEventListener("change", async function() {
    const team = this.value;
    const countDiv = "team-pass-count-right";
    const successDiv = "team-pass-success-right";

    if (!team) return;

    const data = await fetch(`http://127.0.0.1:5001/api/pass_summary_by_team?team=${team}`).then(res => res.json());
    drawBarChart(countDiv, data.throw_type, data.count, `${team} throwing counts`, 'counts');
    drawBarChart(successDiv, data.throw_type, data.success_rate.map(v => v*100), `${team} throwing completion rate`, 'completion rate %');
});

// --------------------------------------------
// Player Pass Stats - Left
document.getElementById("player-team-select-left").addEventListener("change", async function() {
    const team = this.value;
    const playerSelect = document.getElementById("player-select-left");

    const players = await fetch(`http://127.0.0.1:5001/api/players_by_team?team=${team}`).then(res => res.json());
    playerSelect.innerHTML = "";
    players.forEach(p => {
        const option = document.createElement("option");
        option.value = p;
        option.textContent = p;
        playerSelect.appendChild(option);
    });
    if (players.length > 0) {
        playerSelect.value = players[0];
        playerSelect.dispatchEvent(new Event("change"));
    }
});

document.getElementById("player-select-left").addEventListener("change", async function() {
    const player = this.value;
    const team = document.getElementById("player-team-select-left").value;
    const countDiv = "player-pass-count-left";
    const successDiv = "player-pass-success-left";

    if (!player) return;

    const data = await fetch(`http://127.0.0.1:5001/api/pass_summary_by_player?team=${team}&player=${player}`).then(res => res.json());
    drawBarChart(countDiv, data.throw_type, data.count, `${player} throwing counts`, 'counts');
    drawBarChart(successDiv, data.throw_type, data.success_rate.map(v => v*100), `${player} throwing completion rate`, 'completion rate %');
});

// Player Pass Stats - Right
document.getElementById("player-team-select-right").addEventListener("change", async function() {
    const team = this.value;
    const playerSelect = document.getElementById("player-select-right");

    const players = await fetch(`http://127.0.0.1:5001/api/players_by_team?team=${team}`).then(res => res.json());
    playerSelect.innerHTML = "";
    players.forEach(p => {
        const option = document.createElement("option");
        option.value = p;
        option.textContent = p;
        playerSelect.appendChild(option);
    });
    if (players.length > 0) {
        playerSelect.value = players[0];
        playerSelect.dispatchEvent(new Event("change"));
    }
});

document.getElementById("player-select-right").addEventListener("change", async function() {
    const player = this.value;
    const team = document.getElementById("player-team-select-right").value;
    const countDiv = "player-pass-count-right";
    const successDiv = "player-pass-success-right";

    if (!player) return;

    const data = await fetch(`http://127.0.0.1:5001/api/pass_summary_by_player?team=${team}&player=${player}`).then(res => res.json());
    drawBarChart(countDiv, data.throw_type, data.count, `${player} throwing counts`, 'counts');
    drawBarChart(successDiv, data.throw_type, data.success_rate.map(v => v*100), `${player} throwing completion rate`, 'completion rate %');
});

// 加载队伍列表
function loadTeamsForNetwork() {
    fetch("http://127.0.0.1:5001/api/team_list")
        .then(res => res.json())
        .then(teams => {
            let sel = document.getElementById("network-team-select");
            sel.innerHTML = "";
            teams.forEach(t => {
                sel.innerHTML += `<option value="${t}">${t}</option>`;
            });
        });
}

loadTeamsForNetwork();


// =============================================
// 传盘网络图可视化：节点大小 & 边粗细 ∝ 传盘次数
// =============================================
// 填充队伍下拉框
function loadNetworkTeams() {
    fetch("http://127.0.0.1:5001/api/team_list")
        .then(res => res.json())
        .then(teams => {
            const sel = document.getElementById("network-team-select");
            sel.innerHTML = "";
            teams.forEach(t => {
                sel.innerHTML += `<option value="${t}">${t}</option>`;
            });
        });
}
loadNetworkTeams();


// 绘制传盘网络图
function drawPassNetwork(containerId, nodes, links) {
    if (!nodes || !links) {
        console.error("Invalid network data:", {nodes, links});
        return;
    }

    const container = d3.select(`#${containerId}`);
    container.selectAll("*").remove();

    const width = container.node().clientWidth;
    const height = container.node().clientHeight;

    const svg = container.append("svg")
        .attr("width", width)
        .attr("height", height);

    const nodeSizeScale = d3.scaleSqrt()
        .domain([0, d3.max(nodes, d => d.count)])
        .range([6, 30]);

    const linkWidthScale = d3.scaleLinear()
        .domain([0, d3.max(links, d => d.count)])
        .range([1, 10]);

    const simulation = d3.forceSimulation(nodes)
        .force("link", d3.forceLink(links).id(d => d.id).distance(120))
        .force("charge", d3.forceManyBody().strength(-250))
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
        .attr("font-size", 12)
        .attr("text-anchor", "middle")
        .attr("dy", -10);

    // 点击节点 → 高亮链路
    node.on("click", function(event, d) {
        const player = d.id;

        node.attr("fill", n => n.id === player ? "#ff5722" : "#bbb");
        link.attr("stroke", l =>
            (l.source.id === player || l.target.id === player) ? "#ff5722" : "#ccc"
        );
        labels.attr("fill", n => n.id === player ? "#ff5722" : "#444");
    });

    simulation.on("tick", () => {
        link
            .attr("x1", d => d.source.x)
            .attr("y1", d => d.source.y)
            .attr("x2", d => d.target.x)
            .attr("y2", d => d.target.y);

        node
            .attr("cx", d => d.x)
            .attr("cy", d => d.y);

        labels
            .attr("x", d => d.x)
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


// 监听队伍选择
document.getElementById("network-team-select").addEventListener("change", function () {
    let team = this.value;

    fetch(`http://127.0.0.1:5001/api/pass_network_by_team?team=${team}`)
        .then(res => res.json())
        .then(data => {
            if (!data.nodes || !data.links) {
                console.error("Invalid network data:", data);
                return;
            }

            drawPassNetwork("passnetwork", data.nodes, data.links);
        })
        .catch(err => console.error("Network fetch error:", err));
});








