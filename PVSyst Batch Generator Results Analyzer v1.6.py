import streamlit as st
import pandas as pd
import plotly.express as px
import io

st.set_page_config(page_title="PVsyst Batch Tool", page_icon="☀️", layout="wide")

st.title("☀️ PVsyst Industrial Batch & Analytics Suite")
st.write("Generate batch parameters for Tilt and Pitch combinations, then analyze the results.")

tab1, tab2 = st.tabs(["📝 1. Parameter Generator", "📊 2. Results Analyzer"])

# ==========================================
# TAB 1: BATCH PARAMETER GENERATOR
# ==========================================
with tab1:
    st.header("Generate Batch Parameters (Tilt x Pitch)")

    col_in1, col_in2 = st.columns(2)
    with col_in1:
        st.subheader("Tilt Range")
        min_tilt = st.number_input("Minimum Tilt (°)", value=5, step=1)
        max_tilt = st.number_input("Maximum Tilt (°)", value=15, step=1)
        tilt_step = st.number_input("Tilt Step (°)", value=1, step=1)
    with col_in2:
        st.subheader("Pitch Range")
        min_pitch = st.number_input("Minimum Pitch (m)", value=0.0, step=0.1)
        max_pitch = st.number_input("Maximum Pitch (m)", value=3.0, step=0.1)
        pitch_step = st.number_input("Pitch Step (m)", value=0.1, step=0.1)

    uploaded_template = st.file_uploader("Upload your base PVsyst Batch CSV template", type="csv",
                                         key="template_upload")

    if uploaded_template is not None:
        raw_bytes = uploaded_template.getvalue()
        try:
            content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            content = raw_bytes.decode("latin-1")

        lines = content.split("\r\n") if "\r\n" in content else content.split("\n")

        metadata_lines = []
        base_comment = "Simul_Comment"

        for line in lines:
            if line.startswith("SIM_"):
                parts = line.split(",")
                if len(parts) >= 4:
                    base_comment = parts[3].strip()
                break
            else:
                metadata_lines.append(line)

        if st.button("🚀 Generate Matrix Batch File"):
            new_sim_lines = []
            sim_counter = 1

            current_tilt = min_tilt
            while current_tilt <= max_tilt:
                current_pitch = min_pitch
                while current_pitch <= (max_pitch + 0.001):
                    new_line = f"SIM_{sim_counter},{current_tilt:.1f},{current_pitch:.2f},{base_comment}"
                    new_sim_lines.append(new_line)
                    sim_counter += 1
                    current_pitch += pitch_step
                current_tilt += tilt_step

            footer = "\n,,,\n,,,\n,,,\nDo not forget to close this file in Excel before returning to PVsyst to initiate the simulation !,,,\n"
            final_csv_content = "\n".join(metadata_lines) + "\n" + "\n".join(new_sim_lines) + footer

            st.success(f"Successfully generated {sim_counter - 1} simulation variations!")

            st.download_button(
                label="📥 Download Matrix Batch CSV",
                data=final_csv_content.encode("utf-8"),
                file_name="Updated_Matrix_BatchParams.CSV",
                mime="text/csv"
            )

# ==========================================
# TAB 2: PVSYST RESULTS ANALYZER
# ==========================================
with tab2:
    st.header("Analyze Simulation Results")
    results_file = st.file_uploader("Upload your completed BatchResults CSV", type="csv", key="results_upload")

    if results_file is not None:
        raw_bytes = results_file.getvalue()
        try:
            content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            content = raw_bytes.decode("latin-1")

        lines = content.split("\r\n") if "\r\n" in content else content.split("\n")

        header1_idx = -1
        for i, line in enumerate(lines):
            if line.startswith("Ident"):
                header1_idx = i
                break

        if header1_idx != -1:
            h1 = lines[header1_idx].split(";")
            h2 = lines[header1_idx + 1].split(";")

            final_headers = []
            for col1, col2 in zip(h1, h2):
                c1 = col1.strip()
                c2 = col2.strip()
                if c1 in ["Plane", "Sheds 3D", "Simul"] and c2 in ["tilt", "pitch", "Comment"]:
                    final_headers.append(c2)
                else:
                    final_headers.append(c1)

            data_lines = [";".join(final_headers)]

            for line in lines[header1_idx + 3:]:
                clean_line = line.replace(";", "").strip()
                if clean_line and not line.startswith("Do not forget"):
                    data_lines.append(line)

            df = pd.read_csv(io.StringIO("\n".join(data_lines)), sep=";")

            for col in df.columns:
                if col not in ['Ident', 'Comment', 'Error'] and not col.startswith('Unnamed'):
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            df = df.dropna(subset=['Ident'])
            df = df.reset_index(drop=True)

            # ---------------------------------------------------------
            # DATA ANALYSIS & SUMMARY SECTION
            # ---------------------------------------------------------
            st.write("---")
            st.write("### 🧠 Automated Insights")

            numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns.tolist()
            default_metric = 'E_Grid' if 'E_Grid' in numeric_cols else numeric_cols[-1]
            view_metric = st.selectbox("Select metric to analyze:", numeric_cols,
                                       index=numeric_cols.index(default_metric))

            if 'tilt' in df.columns and 'pitch' in df.columns:
                # Identify the best and worst rows mathematically
                best_row = df.loc[df[view_metric].idxmax()]
                worst_row = df.loc[df[view_metric].idxmin()]

                diff_val = best_row[view_metric] - worst_row[view_metric]

                # Print the AI Context Summary
                st.info(f"""
                **Analysis Summary:**
                The dataset contains **{len(df)}** simulation runs varying Tilt and Pitch. 

                * 🏆 **Optimal Setup:** The highest {view_metric} is **{best_row[view_metric]:,.3f}**, achieved by setting the layout to a **{best_row['tilt']}° Tilt** and a **{best_row['pitch']}m Pitch** ({best_row['Ident']}).
                * ⚠️ **Worst Setup:** The lowest {view_metric} is **{worst_row[view_metric]:,.3f}**, found at a **{worst_row['tilt']}° Tilt** and a **{worst_row['pitch']}m Pitch** ({worst_row['Ident']}).

                **Takeaway:** Optimizing this layout from the worst-case scenario to the best-case scenario results in a direct performance gain of **{diff_val:,.3f} {view_metric}**.
                """)

                # ---------------------------------------------------------
                # ALL-IN-ONE SIDE-BY-SIDE HIGHLIGHT CHART
                # ---------------------------------------------------------
                st.write(f"### 📊 All Simulations Comparison: {view_metric}")

                # Create a column that combines tilt and pitch for the hover label
                df['Layout_Details'] = "Tilt: " + df['tilt'].astype(str) + "° | Pitch: " + df['pitch'].astype(str) + "m"

                # Logic to dynamically assign color categories based on performance
                max_val = df[view_metric].max()
                min_val = df[view_metric].min()


                def assign_performance_status(val):
                    if val == max_val:
                        return 'Highest Performance'
                    elif val == min_val:
                        return 'Lowest Performance'
                    else:
                        return 'Standard Runs'


                df['Performance Status'] = df[view_metric].apply(assign_performance_status)

                # Build the Bar Chart with custom colors mapping to the statuses we just created
                fig_bar = px.bar(
                    df,
                    x='Ident',
                    y=view_metric,
                    color='Performance Status',
                    color_discrete_map={
                        'Highest Performance': '#00cc96',  # Bright Green
                        'Lowest Performance': '#ef553b',  # Bright Red
                        'Standard Runs': '#b0b8c4'  # Muted Gray
                    },
                    hover_name='Layout_Details',
                    hover_data={'Ident': True, view_metric: True, 'Performance Status': False, 'Layout_Details': False},
                    title=f"Full Simulation Batch: Highlighting Best and Worst Outcomes"
                )

                # Clean up the chart's appearance
                fig_bar.update_layout(
                    xaxis_title="Simulation Variant (Ident)",
                    yaxis_title=view_metric,
                    xaxis={'categoryorder': 'array', 'categoryarray': df['Ident']}  # Keeps SIM_1, SIM_2 in exact order
                )

                st.plotly_chart(fig_bar, use_container_width=True)

            else:
                st.warning("Cannot generate graphs: 'tilt' and 'pitch' columns are required but missing from the file.")

        else:
            st.error("Could not find the standard PVsyst 'Ident' header marker.")