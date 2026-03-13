"""
Alternative Chart Generation Script
Generates analytics charts server-side using matplotlib instead of Chart.js
This can be used as a fallback if the JavaScript charts aren't working
"""

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
import json
from pathlib import Path


def generate_analytics_charts(page_views_data, interactions_data, output_dir='static/analytics_charts'):
    """
    Generate PNG charts from analytics data

    Args:
        page_views_data: List of dicts with 'timestamp' and 'value' keys
        interactions_data: List of dicts with 'timestamp' and 'value' keys
        output_dir: Directory to save the generated charts

    Returns:
        dict with paths to generated chart images
    """
    # Create output directory if it doesn't exist
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Set style
    plt.style.use('seaborn-v0_8-darkgrid')

    # Generate Page Views Chart
    page_views_chart_path = generate_line_chart(
        data=page_views_data,
        title='Page Views Over Time',
        ylabel='Page Views',
        color='#6c757d',
        output_file=output_path / 'page_views_chart.png'
    )

    # Generate Interactions Chart
    interactions_chart_path = generate_bar_chart(
        data=interactions_data,
        title='User Interactions Over Time',
        ylabel='Interactions',
        color='#6c757d',
        output_file=output_path / 'interactions_chart.png'
    )

    return {
        'page_views_chart': str(page_views_chart_path),
        'interactions_chart': str(interactions_chart_path)
    }


def generate_line_chart(data, title, ylabel, color, output_file):
    """Generate a line chart"""
    if not data:
        return create_no_data_chart(title, output_file)

    # Parse data
    timestamps = [datetime.fromisoformat(item['timestamp']) for item in data]
    values = [item['value'] for item in data]

    # Create larger figure for better readability
    fig, ax = plt.subplots(figsize=(14, 6))

    # Plot line
    ax.plot(timestamps, values, color=color, linewidth=2.5, marker='o', markersize=6)
    ax.fill_between(timestamps, values, alpha=0.1, color=color)

    # Formatting with larger fonts
    ax.set_title(title, fontsize=18, fontweight='bold', pad=20)
    ax.set_ylabel(ylabel, fontsize=14)
    ax.grid(True, alpha=0.3)

    # Format x-axis with larger font
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d %H:%M'))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    plt.xticks(rotation=45, ha='right', fontsize=12)
    plt.yticks(fontsize=12)

    # Set y-axis to start at 0
    ax.set_ylim(bottom=0)

    # Tight layout
    plt.tight_layout()

    # Save with higher DPI for better quality
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_file


def generate_bar_chart(data, title, ylabel, color, output_file):
    """Generate a bar chart"""
    if not data:
        return create_no_data_chart(title, output_file)

    # Parse data
    timestamps = [datetime.fromisoformat(item['timestamp']) for item in data]
    values = [item['value'] for item in data]

    # Create larger figure for better readability
    fig, ax = plt.subplots(figsize=(14, 6))

    # Plot bars
    ax.bar(timestamps, values, color=color, alpha=0.6, edgecolor=color, linewidth=1.5)

    # Formatting with larger fonts
    ax.set_title(title, fontsize=18, fontweight='bold', pad=20)
    ax.set_ylabel(ylabel, fontsize=14)
    ax.grid(True, alpha=0.3, axis='y')

    # Format x-axis with larger font
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d %H:%M'))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    plt.xticks(rotation=45, ha='right', fontsize=12)
    plt.yticks(fontsize=12)

    # Set y-axis to start at 0
    ax.set_ylim(bottom=0)

    # Tight layout
    plt.tight_layout()

    # Save with higher DPI for better quality
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_file


def create_no_data_chart(title, output_file):
    """Create a placeholder chart when no data is available"""
    fig, ax = plt.subplots(figsize=(10, 4))

    ax.text(0.5, 0.5, 'No data available',
            horizontalalignment='center',
            verticalalignment='center',
            transform=ax.transAxes,
            fontsize=16,
            color='#6c757d',
            alpha=0.5)

    ax.set_title(title, fontsize=14, fontweight='bold', pad=15)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')

    plt.tight_layout()
    plt.savefig(output_file, dpi=100, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_file


# Example usage
if __name__ == '__main__':
    # Sample data (replace with actual data from your view)
    page_views_data = [
        {'timestamp': '2025-11-24T08:00:00', 'value': 5},
        {'timestamp': '2025-11-24T09:00:00', 'value': 8},
        {'timestamp': '2025-11-24T10:00:00', 'value': 12},
        {'timestamp': '2025-11-24T11:00:00', 'value': 7},
        {'timestamp': '2025-11-24T12:00:00', 'value': 15},
    ]

    interactions_data = [
        {'timestamp': '2025-11-24T08:00:00', 'value': 3},
        {'timestamp': '2025-11-24T09:00:00', 'value': 6},
        {'timestamp': '2025-11-24T10:00:00', 'value': 9},
        {'timestamp': '2025-11-24T11:00:00', 'value': 4},
        {'timestamp': '2025-11-24T12:00:00', 'value': 11},
    ]

    # Generate charts
    chart_paths = generate_analytics_charts(page_views_data, interactions_data)
    print("Charts generated:")
    for name, path in chart_paths.items():
        print(f"  {name}: {path}")
