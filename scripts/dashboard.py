"""
dashboard.py
Interactive Plotly Dash dashboard for LogStream analytics.
Modern, beautiful design with fixed data fetching.
"""

import os
from datetime import datetime, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
from dotenv import load_dotenv
import psycopg2

load_dotenv()

# ─── Database Connection ────────────────────────────────────────────────────
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", 5432))


def get_db_connection():
    """Create PostgreSQL connection."""
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        port=POSTGRES_PORT,
    )


# ─── Data Fetching Functions (FIXED) ────────────────────────────────────────

def fetch_error_rates():
    """Fetch error rate data from materialized view."""
    try:
        conn = get_db_connection()
        query = """
            SELECT service_name, total_logs, error_count, error_rate_percent, last_log_at
            FROM mv_error_rate_24h
            ORDER BY error_rate_percent DESC;
        """
        df = pd.read_sql(query, conn)
        conn.close()
        
        # If empty, return dummy data for testing
        if df.empty:
            print("[WARN] mv_error_rate_24h is empty")
            return pd.DataFrame({
                'service_name': ['No data'],
                'total_logs': [0],
                'error_count': [0],
                'error_rate_percent': [0.0],
                'last_log_at': [datetime.now()]
            })
        return df
    except Exception as e:
        print(f"Error fetching error rates: {e}")
        return pd.DataFrame()


def fetch_log_volume_trends():
    """Fetch hourly log volume trends - FIXED VERSION."""
    try:
        conn = get_db_connection()
        # Use raw log_entries if materialized view is empty
        query = """
            SELECT 
                DATE_TRUNC('hour', timestamp) as hour,
                service_name,
                level,
                COUNT(*) as log_count
            FROM log_entries
            WHERE timestamp >= NOW() - INTERVAL '24 hours'
            GROUP BY 1, 2, 3
            ORDER BY 1 DESC;
        """
        df = pd.read_sql(query, conn)
        conn.close()
        
        if df.empty:
            print("[WARN] No log volume data in last 24h")
        else:
            print(f"[INFO] Fetched {len(df)} log volume records")
            
        return df
    except Exception as e:
        print(f"Error fetching log volume: {e}")
        return pd.DataFrame()


def fetch_service_health():
    """Fetch service health summary."""
    try:
        conn = get_db_connection()
        query = """
            SELECT service_name, last_log_at, total_logs, errors_24h, 
                   error_rate_24h, status
            FROM mv_service_health
            ORDER BY error_rate_24h DESC;
        """
        df = pd.read_sql(query, conn)
        conn.close()
        
        if df.empty:
            print("[WARN] mv_service_health is empty")
        
        return df
    except Exception as e:
        print(f"Error fetching service health: {e}")
        return pd.DataFrame()


def fetch_common_errors(limit=10):
    """Fetch most common error messages."""
    try:
        conn = get_db_connection()
        query = f"""
            SELECT service_name, message, COUNT(*) as occurrences
            FROM log_entries
            WHERE level = 'ERROR'
              AND timestamp >= NOW() - INTERVAL '24 hours'
            GROUP BY service_name, message
            ORDER BY occurrences DESC
            LIMIT {limit};
        """
        df = pd.read_sql(query, conn)
        conn.close()
        
        if df.empty:
            print("[WARN] No errors found in last 24h")
        
        return df
    except Exception as e:
        print(f"Error fetching common errors: {e}")
        return pd.DataFrame()


def fetch_level_distribution():
    """Fetch log level distribution across services."""
    try:
        conn = get_db_connection()
        query = """
            SELECT service_name, level, COUNT(*) as count
            FROM log_entries
            WHERE timestamp >= NOW() - INTERVAL '24 hours'
            GROUP BY service_name, level
            ORDER BY service_name, level;
        """
        df = pd.read_sql(query, conn)
        conn.close()
        
        if df.empty:
            print("[WARN] No log level distribution data")
        
        return df
    except Exception as e:
        print(f"Error fetching level distribution: {e}")
        return pd.DataFrame()


def fetch_total_stats():
    """Fetch overall statistics."""
    try:
        conn = get_db_connection()
        query = """
            SELECT 
                COUNT(*) as total_logs,
                COUNT(DISTINCT service_name) as total_services,
                COUNT(*) FILTER (WHERE level = 'ERROR') as total_errors,
                COUNT(*) FILTER (WHERE timestamp >= NOW() - INTERVAL '1 hour') as logs_last_hour
            FROM log_entries
            WHERE timestamp >= NOW() - INTERVAL '24 hours';
        """
        df = pd.read_sql(query, conn)
        conn.close()
        return df.iloc[0] if not df.empty else None
    except Exception as e:
        print(f"Error fetching total stats: {e}")
        return None


# ─── Visualization Functions (IMPROVED) ─────────────────────────────────────

def create_error_rate_bar_chart(df):
    """Beautiful bar chart of error rates by service."""
    if df.empty:
        return create_empty_chart("No error rate data available")
    
    fig = go.Figure(data=[
        go.Bar(
            x=df['service_name'],
            y=df['error_rate_percent'],
            text=df['error_rate_percent'].apply(lambda x: f'{x:.2f}%'),
            textposition='outside',
            marker=dict(
                color=df['error_rate_percent'],
                colorscale='Reds',
                line=dict(color='rgba(0,0,0,0.3)', width=1)
            ),
            hovertemplate='<b>%{x}</b><br>' +
                         'Error Rate: %{y:.2f}%<br>' +
                         '<extra></extra>'
        )
    ])
    
    fig.update_layout(
        title=dict(
            text='<b>Error Rate by Service</b><br><sub>Last 24 Hours</sub>',
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(title='Service', tickangle=-45),
        yaxis=dict(title='Error Rate (%)'),
        height=450,
        template='plotly_white',
        showlegend=False,
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
    )
    return fig


def create_log_volume_line_chart(df):
    """Beautiful line chart showing log volume over time - FIXED."""
    if df.empty:
        return create_empty_chart("No log volume data in the last 24 hours")
    
    # Aggregate by hour and service
    df_agg = df.groupby(['hour', 'service_name'])['log_count'].sum().reset_index()
    
    # Sort by time
    df_agg = df_agg.sort_values('hour')
    
    print(f"[DEBUG] Log volume chart data points: {len(df_agg)}")
    
    fig = px.line(
        df_agg,
        x='hour',
        y='log_count',
        color='service_name',
        markers=True,
        title='<b>Log Volume Trends</b><br><sub>Hourly Breakdown</sub>',
        labels={'log_count': 'Log Count', 'hour': 'Time', 'service_name': 'Service'},
    )
    
    fig.update_traces(
        line=dict(width=3),
        marker=dict(size=8)
    )
    
    fig.update_layout(
        xaxis_title='Time',
        yaxis_title='Number of Logs',
        height=450,
        template='plotly_white',
        hovermode='x unified',
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
    )
    return fig


def create_service_health_table(df):
    """Modern health status table."""
    if df.empty:
        return create_empty_chart("No service health data")
    
    status_colors = {
        'HEALTHY': '#28a745',
        'DEGRADED': '#ffc107',
        'CRITICAL': '#dc3545'
    }
    
    df['status_color'] = df['status'].map(status_colors)
    
    fig = go.Figure(data=[go.Table(
        columnwidth=[150, 200, 120, 100, 100],
        header=dict(
            values=['<b>Service</b>', '<b>Last Activity</b>', '<b>Error Rate</b>', 
                    '<b>Total Errors</b>', '<b>Status</b>'],
            fill_color='#1a1a2e',
            font=dict(color='white', size=13, family='Arial'),
            align='left',
            height=40
        ),
        cells=dict(
            values=[
                df['service_name'],
                df['last_log_at'].dt.strftime('%Y-%m-%d %H:%M'),
                df['error_rate_24h'].apply(lambda x: f'{x:.2f}%' if pd.notna(x) else '0.00%'),
                df['errors_24h'],
                df['status']
            ],
            fill_color=[
                ['#f8f9fa'] * len(df),
                ['#f8f9fa'] * len(df),
                ['#f8f9fa'] * len(df),
                ['#f8f9fa'] * len(df),
                df['status_color']
            ],
            font=dict(
                color=[['black']*len(df)]*4 + [['white']*len(df)],
                size=12
            ),
            align='left',
            height=35
        )
    )])
    
    fig.update_layout(
        title=dict(
            text='<b>Service Health Dashboard</b>',
            x=0.5,
            xanchor='center'
        ),
        height=350,
        margin=dict(l=20, r=20, t=60, b=20)
    )
    return fig


def create_common_errors_bar_chart(df):
    """Beautiful horizontal bar chart of most common errors."""
    if df.empty:
        return create_empty_chart("No errors in the last 24 hours 🎉")
    
    # Truncate long messages
    df['short_message'] = df['message'].str[:60] + '...'
    
    fig = px.bar(
        df,
        y='short_message',
        x='occurrences',
        color='service_name',
        orientation='h',
        text='occurrences',
        title='<b>Top 10 Most Common Errors</b><br><sub>Last 24 Hours</sub>',
        labels={'occurrences': 'Occurrences', 'short_message': 'Error Message'},
    )
    
    fig.update_traces(
        textposition='outside',
        marker=dict(line=dict(color='rgba(0,0,0,0.3)', width=1))
    )
    
    fig.update_layout(
        height=500,
        yaxis={'categoryorder': 'total ascending'},
        template='plotly_white',
        showlegend=True,
        legend_title_text='Service',
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
    )
    return fig


def create_level_distribution_pie_chart(df):
    """Beautiful pie chart showing distribution of log levels."""
    if df.empty:
        return create_empty_chart("No log level data")
    
    df_total = df.groupby('level')['count'].sum().reset_index()
    
    colors = {
        'ERROR': '#dc3545',
        'WARN': '#ffc107',
        'INFO': '#17a2b8',
        'DEBUG': '#6c757d',
        'TRACE': '#e9ecef'
    }
    
    fig = go.Figure(data=[go.Pie(
        labels=df_total['level'],
        values=df_total['count'],
        hole=0.4,  # Donut chart
        marker=dict(
            colors=[colors.get(level, '#6c757d') for level in df_total['level']],
            line=dict(color='white', width=2)
        ),
        textinfo='label+percent',
        textfont=dict(size=14),
        hovertemplate='<b>%{label}</b><br>Count: %{value}<br>Percent: %{percent}<extra></extra>'
    )])
    
    fig.update_layout(
        title=dict(
            text='<b>Log Level Distribution</b><br><sub>Last 24 Hours</sub>',
            x=0.5,
            xanchor='center'
        ),
        height=450,
        template='plotly_white',
        showlegend=True,
        legend=dict(orientation="v", x=1.1, y=0.5),
        paper_bgcolor='rgba(0,0,0,0)',
    )
    return fig


def create_level_stacked_area_chart(df):
    """Stacked area chart showing log levels over time - FIXED."""
    if df.empty:
        return create_empty_chart("No log data for stacked area chart")
    
    # Create pivot table
    df_pivot = df.pivot_table(
        index='hour',
        columns='level',
        values='log_count',
        aggfunc='sum',
        fill_value=0
    ).reset_index()
    
    # Sort by hour
    df_pivot = df_pivot.sort_values('hour')
    
    print(f"[DEBUG] Stacked area chart data points: {len(df_pivot)}")
    
    if len(df_pivot) == 0:
        return create_empty_chart("No hourly log data available")
    
    fig = go.Figure()
    
    colors = {
        'ERROR': '#dc3545',
        'WARN': '#ffc107',
        'INFO': '#17a2b8',
        'DEBUG': '#6c757d',
        'TRACE': '#e9ecef'
    }
    
    # Add traces in reverse order so ERROR is on top
    for level in ['TRACE', 'DEBUG', 'INFO', 'WARN', 'ERROR']:
        if level in df_pivot.columns:
            fig.add_trace(go.Scatter(
                x=df_pivot['hour'],
                y=df_pivot[level],
                name=level,
                mode='lines',
                stackgroup='one',
                fillcolor=colors.get(level, '#6c757d'),
                line=dict(width=1, color=colors.get(level, '#6c757d')),
                hovertemplate='<b>%{fullData.name}</b><br>Count: %{y}<extra></extra>'
            ))
    
    fig.update_layout(
        title=dict(
            text='<b>Log Levels Over Time</b><br><sub>Stacked Area View</sub>',
            x=0.5,
            xanchor='center'
        ),
        xaxis_title='Time',
        yaxis_title='Log Count',
        height=450,
        template='plotly_white',
        hovermode='x unified',
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
    )
    return fig


def create_empty_chart(message):
    """Create an empty chart with a message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper",
        x=0.5, y=0.5,
        showarrow=False,
        font=dict(size=16, color='gray')
    )
    fig.update_layout(
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        template='plotly_white',
        height=300
    )
    return fig


def create_stat_card(title, value, subtitle, color):
    """Create a stat card component."""
    return dbc.Card([
        dbc.CardBody([
            html.H6(title, className="text-muted mb-2"),
            html.H2(value, className="mb-1", style={"color": color, "fontWeight": "bold"}),
            html.P(subtitle, className="text-muted small mb-0")
        ])
    ], className="shadow-sm", style={"borderLeft": f"4px solid {color}"})


# ─── Dash App Setup ─────────────────────────────────────────────────────────

app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.BOOTSTRAP,
        "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css"
    ],
    suppress_callback_exceptions=True
)

app.title = "LogStream Analytics Dashboard"

# ─── Layout (BEAUTIFUL VERSION) ─────────────────────────────────────────────

app.layout = dbc.Container([
    # Header
    dbc.Row([
        dbc.Col([
            html.Div([
                html.H1([
                    html.I(className="fas fa-chart-line me-3", style={"color": "#0066cc"}),
                    "LogStream Analytics"
                ], className="mb-2", style={"fontWeight": "700"}),
                html.P(
                    "Real-time log monitoring and analytics for microservices",
                    className="lead text-muted"
                )
            ], className="text-center my-4")
        ])
    ]),
    
    # Control Bar
    dbc.Row([
        dbc.Col([
            dbc.Button(
                [html.I(className="fas fa-sync-alt me-2"), "Refresh Data"],
                id="refresh-button",
                color="primary",
                className="shadow-sm"
            ),
        ], width="auto"),
        dbc.Col([
            html.Div([
                html.I(className="fas fa-clock me-2"),
                html.Span(id="last-updated", className="text-muted")
            ])
        ], className="d-flex align-items-center")
    ], className="mb-4"),
    
    html.Hr(),
    
    # Stats Cards
    dbc.Row([
        dbc.Col(html.Div(id="stat-card-1"), width=3),
        dbc.Col(html.Div(id="stat-card-2"), width=3),
        dbc.Col(html.Div(id="stat-card-3"), width=3),
        dbc.Col(html.Div(id="stat-card-4"), width=3),
    ], className="mb-4"),
    
    # Service Health Summary
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dcc.Graph(id='health-table', config={'displayModeBar': False})
                ])
            ], className="shadow-sm")
        ], width=12)
    ], className="mb-4"),
    
    # Error Rate and Log Level Distribution
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dcc.Graph(id='error-rate-chart', config={'displayModeBar': False})
                ])
            ], className="shadow-sm")
        ], width=6),
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dcc.Graph(id='level-distribution-pie', config={'displayModeBar': False})
                ])
            ], className="shadow-sm")
        ], width=6)
    ], className="mb-4"),
    
    # Log Volume Trends
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dcc.Graph(id='log-volume-chart', config={'displayModeBar': False})
                ])
            ], className="shadow-sm")
        ], width=12)
    ], className="mb-4"),
    
    # Stacked Area Chart
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dcc.Graph(id='level-stacked-chart', config={'displayModeBar': False})
                ])
            ], className="shadow-sm")
        ], width=12)
    ], className="mb-4"),
    
    # Common Errors
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dcc.Graph(id='common-errors-chart', config={'displayModeBar': False})
                ])
            ], className="shadow-sm")
        ], width=12)
    ], className="mb-4"),
    
    # Auto-refresh interval (every 30 seconds)
    dcc.Interval(
        id='interval-component',
        interval=30*1000,
        n_intervals=0
    ),
    
    # Footer
    html.Hr(),
    dbc.Row([
        dbc.Col([
            html.P([
                html.I(className="fas fa-code me-2"),
                "LogStream v1.0 | Data Engineering Team 13 | ",
                html.A("Documentation", href="#", className="text-decoration-none")
            ], className="text-center text-muted small")
        ])
    ], className="mb-4")
], fluid=True, style={"backgroundColor": "#f8f9fa"})


# ─── Callbacks ──────────────────────────────────────────────────────────────

@app.callback(
    [
        Output('stat-card-1', 'children'),
        Output('stat-card-2', 'children'),
        Output('stat-card-3', 'children'),
        Output('stat-card-4', 'children'),
        Output('health-table', 'figure'),
        Output('error-rate-chart', 'figure'),
        Output('log-volume-chart', 'figure'),
        Output('common-errors-chart', 'figure'),
        Output('level-distribution-pie', 'figure'),
        Output('level-stacked-chart', 'figure'),
        Output('last-updated', 'children')
    ],
    [
        Input('refresh-button', 'n_clicks'),
        Input('interval-component', 'n_intervals')
    ]
)
def update_dashboard(n_clicks, n_intervals):
    """Update all dashboard components."""
    try:
        # Fetch data
        stats = fetch_total_stats()
        df_health = fetch_service_health()
        df_errors = fetch_error_rates()
        df_volume = fetch_log_volume_trends()
        df_common = fetch_common_errors(limit=10)
        df_levels = fetch_level_distribution()
        
        # Create stat cards
        if stats is not None:
            card1 = create_stat_card(
                "Total Logs (24h)",
                f"{stats['total_logs']:,}",
                "Last 24 hours",
                "#0066cc"
            )
            card2 = create_stat_card(
                "Active Services",
                f"{stats['total_services']}",
                "Monitored services",
                "#28a745"
            )
            card3 = create_stat_card(
                "Total Errors",
                f"{stats['total_errors']:,}",
                "Last 24 hours",
                "#dc3545"
            )
            card4 = create_stat_card(
                "Recent Activity",
                f"{stats['logs_last_hour']:,}",
                "Last hour",
                "#ffc107"
            )
        else:
            card1 = card2 = card3 = card4 = html.Div("Loading...")
        
        # Create visualizations
        health_fig = create_service_health_table(df_health)
        error_fig = create_error_rate_bar_chart(df_errors)
        volume_fig = create_log_volume_line_chart(df_volume)
        common_fig = create_common_errors_bar_chart(df_common)
        pie_fig = create_level_distribution_pie_chart(df_levels)
        stacked_fig = create_level_stacked_area_chart(df_volume)
        
        last_updated = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        
        return (card1, card2, card3, card4, health_fig, error_fig, volume_fig, 
                common_fig, pie_fig, stacked_fig, last_updated)
    
    except Exception as e:
        print(f"[ERROR] Dashboard update failed: {e}")
        import traceback
        traceback.print_exc()
        
        # Return error state
        error_card = html.Div(f"Error: {str(e)}", className="text-danger")
        empty_fig = create_empty_chart(f"Error: {str(e)}")
        
        return (error_card, error_card, error_card, error_card,
                empty_fig, empty_fig, empty_fig, empty_fig, empty_fig, empty_fig,
                "Error loading data")


if __name__ == '__main__':
    print("=" * 60)
    print("🚀 Starting LogStream Analytics Dashboard")
    print("=" * 60)
    print(f"📊 Dashboard will be available at: http://0.0.0.0:8050")
    print(f"🔄 Auto-refresh: Every 30 seconds")
    print(f"🗄️  Database: {POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}")
    print("=" * 60)
    
    app.run_server(host='0.0.0.0', port=8050, debug=True)