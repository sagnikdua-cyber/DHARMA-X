"""
Helpers Utility Module for DHARMA-X.

Provides custom Streamlit injections for the Crisis Command Center theme:
- Parchment-white background and golden accent styles.
- Professional sans-serif typography (Outfit font).
- CSS overrides to disable transitions and animations.
- Reusable UI block decorators.
"""

import streamlit as st


def get_theme_colors() -> dict:
    """
    Returns the core hex codes for the DHARMA-X design system.
    """
    return {
        "gold": "#D4AF37",
        "parchment_bg": "#FAF9F6",
        "card_bg": "#FFFFFF",
        "text": "#1F1E1A",
        "muted_text": "#757268",
        "border": "#E8E2D2",
        "alert_red": "#B22222",
        "alert_orange": "#D2691E",
        "alert_green": "#2E8B57"
    }


def inject_custom_css() -> None:
    """
    Injects custom CSS to style the Streamlit interface to look like
    a premium Crisis Command Center.
    - Soft parchment texture color background.
    - Golden accents and borders.
    - Rounded card containers.
    - Clean typography (Outfit font).
    - Hard disable on animations/transitions.
    """
    colors = get_theme_colors()
    
    css = f"""
    <style>
        /* Import Google Font */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
        
        /* Apply Typography and Background */
        html, body, [data-testid="stAppViewContainer"] {{
            font-family: 'Outfit', sans-serif !important;
            background: radial-gradient(circle, {colors["parchment_bg"]} 0%, #F5F2E9 100%) !important;
            color: {colors["text"]} !important;
        }}

        /* Sidebar Styling */
        [data-testid="stSidebar"] {{
            background-color: #F0EDE1 !important;
            border-right: 2px solid {colors["gold"]} !important;
        }}
        
        [data-testid="stSidebar"] * {{
            color: {colors["text"]} !important;
            font-family: 'Outfit', sans-serif !important;
        }}

        /* Smooth Entrance & Micro-Interactions */
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(6px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        @keyframes pulseSkeleton {{
            0% {{ background-position: 0% 50%; }}
            50% {{ background-position: 100% 50%; }}
            100% {{ background-position: 0% 50%; }}
        }}
        @keyframes pulseBadge {{
            0% {{ box-shadow: 0 0 0 0 rgba(178, 34, 34, 0.4); }}
            70% {{ box-shadow: 0 0 0 6px rgba(178, 34, 34, 0); }}
            100% {{ box-shadow: 0 0 0 0 rgba(178, 34, 34, 0); }}
        }}

        /* Custom Cards Styling */
        .crisis-card {{
            background-color: {colors["card_bg"]};
            border: 1px solid {colors["border"]};
            border-top: 4px solid {colors["gold"]};
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 16px;
            box-shadow: 0 4px 10px rgba(0, 0, 0, 0.03);
            animation: fadeIn 0.4s ease-out;
            transition: transform 0.2s ease, box-shadow 0.2s ease !important;
        }}
        .crisis-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 15px rgba(212, 175, 55, 0.12) !important;
        }}
        
        .crisis-card-title {{
            font-size: 1.15rem;
            font-weight: 600;
            color: {colors["text"]};
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .crisis-card-content {{
            font-size: 0.95rem;
            color: {colors["muted_text"]};
        }}

        /* Metric Widgets Overrides */
        [data-testid="stMetricValue"] {{
            font-size: 2.2rem !important;
            font-weight: 700 !important;
            color: {colors["gold"]} !important;
        }}
        
        [data-testid="stMetricLabel"] {{
            font-size: 0.85rem !important;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {colors["muted_text"]} !important;
        }}

        /* Buttons Styling */
        div.stButton > button {{
            background-color: {colors["card_bg"]} !important;
            color: {colors["text"]} !important;
            border: 1px solid {colors["gold"]} !important;
            border-radius: 8px !important;
            padding: 8px 16px !important;
            font-weight: 600 !important;
        }}
        
        div.stButton > button:hover {{
            background-color: {colors["gold"]} !important;
            color: #FFFFFF !important;
            border-color: {colors["gold"]} !important;
        }}

        /* Clean Headers */
        h1, h2, h3, h4 {{
            font-family: 'Outfit', sans-serif !important;
            font-weight: 700 !important;
            color: {colors["text"]} !important;
        }}
        
        h1 {{
            border-bottom: 2px solid {colors["gold"]};
            padding-bottom: 8px;
            margin-bottom: 24px;
        }}

        /* Info Alert Boxes Customizations */
        .stAlert {{
            border-radius: 8px !important;
            border-left: 5px solid {colors["gold"]} !important;
            background-color: {colors["card_bg"]} !important;
        }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def render_card(title: str, content: str, header_icon: str = "🛡️") -> None:
    """
    Renders a unified rounded container card with gold accent borders.
    
    Args:
        title (str): Title header of the card.
        content (str): Text body to render in the card.
        header_icon (str): Emoji icon displayed next to the title.
    """
    colors = get_theme_colors()
    card_html = f"""
    <div class="crisis-card">
        <div class="crisis-card-title">
            <span style="color: {colors["gold"]};">{header_icon}</span> {title}
        </div>
        <div class="crisis-card-content">
            {content}
        </div>
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str) -> None:
    """
    Renders a consistent page header with subtitle.
    
    Args:
        title (str): Main page header title.
        subtitle (str): Explanatory subtitle string.
    """
    st.markdown(f"# 🛡️ {title}")
    st.markdown(f"* {subtitle} *")
    st.write("---")


def format_briefing_html(briefing_text: str) -> str:
    """
    Translates basic markdown formatting from executive briefings (###, **, `, \\n)
    into standard, properly closed, safe HTML.
    
    Args:
        briefing_text (str): Source markdown-formatted briefing.
        
    Returns:
        str: Fully formatted HTML block.
    """
    colors = get_theme_colors()
    lines = briefing_text.split('\n')
    html_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('### '):
            html_lines.append(f'<h4 style="margin-top:0; color:{colors["gold"]}; margin-bottom:8px;">{stripped[4:]}</h4>')
        elif stripped == "":
            html_lines.append('<br>')
        else:
            # Replace **bold** tags by alternating <b> and </b>
            parts = line.split('**')
            new_line = ""
            for idx, part in enumerate(parts):
                if idx % 2 == 1:
                    new_line += f'<b>{part}</b>'
                else:
                    new_line += part
            
            # Replace `code` ticks by alternating <code> and </code>
            parts = new_line.split('`')
            final_line = ""
            for idx, part in enumerate(parts):
                if idx % 2 == 1:
                    final_line += f'<code style="background-color:#F0EDE1; padding:2px 4px; border-radius:4px; font-family:monospace; color:{colors["text"]};">{part}</code>'
                else:
                    final_line += part
            
            html_lines.append(final_line)
            
    # Combine lines and wrap in a clean styled div card
    return f"""
    <div style="background-color: {colors["card_bg"]}; border: 1px solid {colors["gold"]}; border-radius: 8px; padding: 20px; font-family: 'Outfit', sans-serif; line-height: 1.6;">
        {"".join(html_lines)}
    </div>
    """


def render_skeleton_loader() -> None:
    """
    Renders a premium pulsing CSS skeleton loader card to prevent blank loading screens.
    """
    st.markdown(
        """
        <div class="crisis-card" style="animation: fadeIn 0.3s ease-out; min-height: 140px;">
            <div style="height: 16px; background: linear-gradient(90deg, #E4E2DD 25%, #FAF9F6 50%, #E4E2DD 75%); background-size: 200% 100%; animation: pulseSkeleton 2s infinite; border-radius: 4px; margin-bottom: 15px; width: 45%;"></div>
            <div style="height: 11px; background: linear-gradient(90deg, #E4E2DD 25%, #FAF9F6 50%, #E4E2DD 75%); background-size: 200% 100%; animation: pulseSkeleton 2s infinite; border-radius: 4px; margin-bottom: 10px; width: 85%;"></div>
            <div style="height: 11px; background: linear-gradient(90deg, #E4E2DD 25%, #FAF9F6 50%, #E4E2DD 75%); background-size: 200% 100%; animation: pulseSkeleton 2s infinite; border-radius: 4px; margin-bottom: 10px; width: 75%;"></div>
            <div style="height: 11px; background: linear-gradient(90deg, #E4E2DD 25%, #FAF9F6 50%, #E4E2DD 75%); background-size: 200% 100%; animation: pulseSkeleton 2s infinite; border-radius: 4px; width: 35%;"></div>
        </div>
        """,
        unsafe_allow_html=True
    )
