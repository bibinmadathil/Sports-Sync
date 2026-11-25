from flask import Blueprint, render_template, jsonify
from database.connection import query_db

leaderboard_bp = Blueprint('leaderboard', __name__, url_prefix='/leaderboard')

@leaderboard_bp.route('/')
def index():
    # Dynamic leaderboard calculation with Gold/Silver/Bronze breakdown
    sql = """
        SELECT 
            d.Department_ID,
            d.Department_Name,
            d.Department_Code,
            COALESCE(SUM(ds.Points), 0) AS Total_Points,
            COUNT(CASE WHEN er.Position = 1 THEN 1 END) AS Gold_Medals,
            COUNT(CASE WHEN er.Position = 2 THEN 1 END) AS Silver_Medals,
            COUNT(CASE WHEN er.Position = 3 THEN 1 END) AS Bronze_Medals,
            (COUNT(CASE WHEN er.Position = 1 THEN 1 END) + 
             COUNT(CASE WHEN er.Position = 2 THEN 1 END) + 
             COUNT(CASE WHEN er.Position = 3 THEN 1 END)) AS Total_Medals
        FROM DEPARTMENT d
        LEFT JOIN DEPARTMENT_SCORE ds ON d.Department_ID = ds.Department_ID
        LEFT JOIN EVENT_RESULT er ON ds.Result_ID = er.Result_ID AND er.Result_Status = 'APPROVED'
        GROUP BY d.Department_ID, d.Department_Name, d.Department_Code
        ORDER BY Total_Points DESC, Gold_Medals DESC, Silver_Medals DESC
    """
    rows = query_db(sql)

    # Assign ranks with tie handling
    ranked_leaderboard = []
    current_rank = 1
    prev_points = None
    prev_gold = None

    for idx, row in enumerate(rows, start=1):
        # Dense ranking style
        row['Rank'] = idx
        ranked_leaderboard.append(row)

    # Event-wise department points breakdown
    event_scores = query_db("""
        SELECT 
            e.Event_Name,
            d.Department_Code,
            ds.Points,
            er.Position
        FROM DEPARTMENT_SCORE ds
        JOIN SPORTS_EVENT e ON ds.Event_ID = e.Event_ID
        JOIN DEPARTMENT d ON ds.Department_ID = d.Department_ID
        JOIN EVENT_RESULT er ON ds.Result_ID = er.Result_ID
        ORDER BY e.Event_ID ASC, er.Position ASC
    """)

    return render_template(
        'leaderboard.html',
        leaderboard=ranked_leaderboard,
        event_scores=event_scores
    )

@leaderboard_bp.route('/api/chart_data')
def chart_data():
    sql = """
        SELECT 
            d.Department_Code,
            COALESCE(SUM(ds.Points), 0) AS Total_Points,
            COUNT(CASE WHEN er.Position = 1 THEN 1 END) AS Gold,
            COUNT(CASE WHEN er.Position = 2 THEN 1 END) AS Silver,
            COUNT(CASE WHEN er.Position = 3 THEN 1 END) AS Bronze
        FROM DEPARTMENT d
        LEFT JOIN DEPARTMENT_SCORE ds ON d.Department_ID = ds.Department_ID
        LEFT JOIN EVENT_RESULT er ON ds.Result_ID = er.Result_ID AND er.Result_Status = 'APPROVED'
        GROUP BY d.Department_Code
        ORDER BY Total_Points DESC
    """
    rows = query_db(sql)
    return jsonify({
        'labels': [r['Department_Code'] for r in rows],
        'points': [r['Total_Points'] for r in rows],
        'gold': [r['Gold'] for r in rows],
        'silver': [r['Silver'] for r in rows],
        'bronze': [r['Bronze'] for r in rows]
    })
