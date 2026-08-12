// Supabase Configuration
const SUPABASE_URL = 'https://fvwdxwdlsceafxgpnbap.supabase.co';
const SUPABASE_ANON_KEY = 'sb_publishable_LuQK8GgQV_jKlJqkZbd-MA_jLas-fht';

// Initialize Supabase client — use window.supabase from the CDN
const sb = window.supabase.createClient(SUPABASE_URL, SUPABASE_ANON_KEY);

// Chart.js Setup
const ctx = document.getElementById('latencyChart').getContext('2d');
const latencyChart = new Chart(ctx, {
    type: 'line',
    data: {
        labels: [],
        datasets: [{
            label: 'Avg Audio Latency (ms)',
            data: [],
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            borderWidth: 2,
            fill: true,
            tension: 0.4
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            y: {
                beginAtZero: true,
                grid: { color: '#334155' },
                ticks: { color: '#94a3b8' }
            },
            x: {
                grid: { display: false },
                ticks: { color: '#94a3b8', maxTicksLimit: 10 }
            }
        },
        plugins: {
            legend: { display: false }
        }
    }
});

// Fetch initial data
async function fetchInitialData() {
    try {
        // Fetch DLQ count
        const { count, error: dlqError } = await sb
            .from('dead_letter_queue')
            .select('*', { count: 'exact', head: true });

        if (!dlqError && count !== null) {
            document.getElementById('dlqCount').textContent = count;
        }

        // Fetch Agent Leaderboard from Materialized View
        const { data: mvData, error: mvError } = await sb
            .from('mv_agent_performance')
            .select('*')
            .order('avg_sentiment_score', { ascending: false });

        if (!mvError && mvData) {
            updateLeaderboard(mvData);
        }

        // Fetch recent telemetry for chart
        const { data: telemetryData, error: telError } = await sb
            .from('fact_telemetry')
            .select('call_timestamp, audio_latency_ms')
            .order('call_timestamp', { ascending: false })
            .limit(50);

        if (!telError && telemetryData) {
            telemetryData.reverse().forEach(row => {
                addChartDataPoint(
                    new Date(row.call_timestamp).toLocaleTimeString(),
                    row.audio_latency_ms
                );
            });
        }
    } catch (err) {
        console.error("Error fetching initial data:", err);
    }
}

function updateLeaderboard(data) {
    const tbody = document.querySelector('#leaderboard tbody');
    tbody.innerHTML = '';

    data.forEach(row => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${row.agent_id}</td>
            <td>${Number(row.avg_sentiment_score).toFixed(2)}</td>
            <td>${Number(row.p95_audio_latency_ms).toFixed(0)} ms</td>
        `;
        tbody.appendChild(tr);
    });
}

function addChartDataPoint(label, value) {
    const maxDataPoints = 50;

    latencyChart.data.labels.push(label);
    latencyChart.data.datasets[0].data.push(value);

    if (latencyChart.data.labels.length > maxDataPoints) {
        latencyChart.data.labels.shift();
        latencyChart.data.datasets[0].data.shift();
    }

    latencyChart.update('none');
}

// Setup Realtime Subscription
function setupRealtime() {
    sb
        .channel('public:fact_telemetry')
        .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'fact_telemetry' }, payload => {
            console.log('New telemetry received!', payload);
            const { call_timestamp, audio_latency_ms } = payload.new;
            addChartDataPoint(new Date(call_timestamp).toLocaleTimeString(), audio_latency_ms);
        })
        .subscribe((status) => {
            const indicator = document.querySelector('.indicator');
            if (status === 'SUBSCRIBED') {
                indicator.classList.add('active');
            } else {
                indicator.classList.remove('active');
            }
        });

    sb
        .channel('public:dead_letter_queue')
        .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'dead_letter_queue' }, payload => {
            const el = document.getElementById('dlqCount');
            el.textContent = parseInt(el.textContent || 0) + 1;
        })
        .subscribe();
}

// Initialize
fetchInitialData();
setupRealtime();
