"""Radiology AI - Streamlit Frontend MVP"""

import streamlit as st

st.set_page_config(
    page_title="Radiology AI",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# API base URL
API_URL = "http://localhost:8000/api/v1"


def init_session_state():
    if "token" not in st.session_state:
        st.session_state.token = None
    if "user" not in st.session_state:
        st.session_state.user = None


init_session_state()


def login_page():
    st.title("Radiology AI Platform")
    st.subheader("Login")

    with st.form("login_form"):
        email = st.text_input("Email", value="doctor@radiology.local")
        password = st.text_input("Password", type="password", value="doctor123")
        submitted = st.form_submit_button("Login")

    if submitted:
        import httpx
        try:
            response = httpx.post(
                f"{API_URL}/auth/login",
                json={"email": email, "password": password},
            )
            if response.status_code == 200:
                data = response.json()
                st.session_state.token = data["access_token"]
                # Get user info
                user_resp = httpx.get(
                    f"{API_URL}/auth/me",
                    headers={"Authorization": f"Bearer {data['access_token']}"},
                )
                if user_resp.status_code == 200:
                    st.session_state.user = user_resp.json()
                st.rerun()
            else:
                st.error(f"Login failed: {response.json().get('detail', 'Unknown error')}")
        except httpx.ConnectError:
            st.error("Cannot connect to API server. Make sure the backend is running on localhost:8000")


def main_app():
    # Sidebar
    with st.sidebar:
        st.title("Radiology AI")
        user = st.session_state.user
        st.write(f"**{user['full_name']}**")
        st.write(f"Role: {user['role']}")

        st.divider()

        page = st.radio(
            "Navigation",
            ["Dashboard", "Upload Image", "Studies", "Reports", "Feedback Stats", "Admin"],
        )

        st.divider()
        if st.button("Logout"):
            st.session_state.token = None
            st.session_state.user = None
            st.rerun()

    # Route to page
    if page == "Dashboard":
        dashboard_page()
    elif page == "Upload Image":
        upload_page()
    elif page == "Studies":
        studies_page()
    elif page == "Reports":
        reports_page()
    elif page == "Feedback Stats":
        feedback_stats_page()
    elif page == "Admin":
        admin_page()


def get_headers():
    return {"Authorization": f"Bearer {st.session_state.token}"}


def api_get(path: str):
    import httpx
    return httpx.get(f"{API_URL}{path}", headers=get_headers(), timeout=30.0)


def api_post(path: str, **kwargs):
    import httpx
    return httpx.post(f"{API_URL}{path}", headers=get_headers(), timeout=300.0, **kwargs)


def api_put(path: str, **kwargs):
    import httpx
    return httpx.put(f"{API_URL}{path}", headers=get_headers(), timeout=30.0, **kwargs)


# ---- Pages ----

def dashboard_page():
    st.header("Dashboard")

    try:
        resp = api_get("/statistics/dashboard")
        if resp.status_code == 200:
            stats = resp.json()

            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Studies Today", stats["total_studies_today"])
            with col2:
                st.metric("Analyses Today", stats["total_analyses_today"])
            with col3:
                st.metric("Reports Approved", stats["total_reports_approved_today"])
            with col4:
                st.metric("Critical Findings", stats["critical_findings_today"])

            col5, col6, col7 = st.columns(3)
            with col5:
                avg_time = stats["avg_processing_time_ms"]
                st.metric("Avg Processing Time", f"{avg_time}ms" if avg_time else "N/A")
            with col6:
                st.metric("Pending Analyses", stats["pending_analyses"])
            with col7:
                st.metric("Pending Reports", stats["pending_reports"])
        else:
            st.warning("Could not load dashboard statistics")
    except Exception as e:
        st.error(f"Error loading dashboard: {e}")

    # Provider health
    st.subheader("AI Provider Status")
    try:
        resp = api_get("/providers/health")
        if resp.status_code == 200:
            health = resp.json()["providers"]
            for provider, is_healthy in health.items():
                status = "Online" if is_healthy else "Offline"
                icon = "+" if is_healthy else "x"
                st.write(f"[{icon}] **{provider}**: {status}")
    except Exception:
        st.info("Could not check provider health")


def upload_page():
    st.header("Upload Medical Image")

    with st.form("upload_form"):
        file = st.file_uploader(
            "Select image file",
            type=["dcm", "dicom", "png", "jpg", "jpeg", "tiff", "bmp"],
        )
        col1, col2 = st.columns(2)
        with col1:
            patient_id = st.text_input("Patient ID", placeholder="PAT-001")
            modality = st.selectbox(
                "Modality",
                ["CR", "CT", "MR", "US", "RET", "MG", "PT", "OT"],
                index=0,
            )
            priority = st.selectbox("Priority", ["routine", "urgent", "stat"])
        with col2:
            body_part = st.text_input("Body Part", placeholder="Chest")
            clinical_history = st.text_area("Clinical History", placeholder="Patient presents with...")

        auto_analyze = st.checkbox("Auto-analyze after upload", value=True)
        provider = st.selectbox("AI Provider", ["default", "openai", "gemini", "ollama"])
        submitted = st.form_submit_button("Upload & Analyze")

    if submitted and file and patient_id:
        with st.spinner("Uploading image..."):
            import httpx
            files = {"file": (file.name, file.getvalue(), file.type or "application/octet-stream")}
            data = {
                "patient_id": patient_id,
                "modality": modality,
                "body_part": body_part,
                "clinical_history": clinical_history,
                "priority": priority,
            }
            resp = httpx.post(
                f"{API_URL}/images/upload",
                files=files,
                data=data,
                headers=get_headers(),
                timeout=60.0,
            )

        if resp.status_code == 201:
            study = resp.json()
            st.success(f"Image uploaded successfully! Study ID: {study['id']}")

            if auto_analyze:
                with st.spinner("Running AI analysis... This may take a moment."):
                    prov = None if provider == "default" else provider
                    analysis_resp = api_post(
                        "/analysis/run",
                        json={"study_id": study["id"], "provider_name": prov},
                    )

                if analysis_resp.status_code == 201:
                    analysis = analysis_resp.json()
                    st.success(f"Analysis completed! Provider: {analysis['provider_name']}")

                    # Display findings
                    st.subheader("AI Findings")
                    for finding in analysis.get("findings", []):
                        severity_colors = {
                            "critical": "red", "severe": "orange",
                            "moderate": "yellow", "mild": "blue", "normal": "green",
                        }
                        color = severity_colors.get(finding["severity"], "gray")
                        st.markdown(
                            f"**{finding['category']}** - {finding.get('location', 'N/A')} "
                            f"| Severity: :{color}[{finding['severity']}] "
                            f"| Confidence: {finding['confidence']:.0%}"
                        )
                        st.write(f"  {finding['description']}")

                    # Generate report
                    with st.spinner("Generating report..."):
                        report_resp = api_post(
                            "/reports/generate",
                            json={
                                "study_id": study["id"],
                                "analysis_id": analysis["id"],
                            },
                        )
                    if report_resp.status_code == 201:
                        st.success("Report generated! Go to Reports page to review.")
                else:
                    st.error(f"Analysis failed: {analysis_resp.json().get('detail', 'Unknown error')}")
        else:
            st.error(f"Upload failed: {resp.json().get('detail', 'Unknown error')}")


def studies_page():
    st.header("Studies")

    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        status_filter = st.selectbox(
            "Status",
            ["All", "uploaded", "analyzing", "analyzed", "reported", "approved"],
        )
    with col2:
        modality_filter = st.selectbox(
            "Modality",
            ["All", "CR", "CT", "MR", "US", "RET", "MG", "PT", "OT"],
        )
    with col3:
        patient_filter = st.text_input("Patient ID")

    # Build query
    params = []
    if status_filter != "All":
        params.append(f"status={status_filter}")
    if modality_filter != "All":
        params.append(f"modality={modality_filter}")
    if patient_filter:
        params.append(f"patient_id={patient_filter}")
    query = "?" + "&".join(params) if params else ""

    resp = api_get(f"/images/studies{query}")
    if resp.status_code == 200:
        data = resp.json()
        studies = data["studies"]
        st.write(f"Total: {data['total']} studies")

        for study in studies:
            with st.expander(
                f"{study['modality']} | Patient: {study['patient_id']} | "
                f"Status: {study['status']} | {study['created_at'][:10]}"
            ):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Study ID:** {study['id']}")
                    st.write(f"**Body Part:** {study.get('body_part', 'N/A')}")
                    st.write(f"**Priority:** {study['priority']}")
                    st.write(f"**Description:** {study.get('description', 'N/A')}")
                with col2:
                    st.write(f"**Referring Physician:** {study.get('referring_physician', 'N/A')}")
                    st.write(f"**Institution:** {study.get('institution', 'N/A')}")
                    st.write(f"**Clinical History:** {study.get('clinical_history', 'N/A')}")

                # Action buttons
                bcol1, bcol2 = st.columns(2)
                with bcol1:
                    if st.button("Run Analysis", key=f"analyze_{study['id']}"):
                        with st.spinner("Analyzing..."):
                            resp = api_post(
                                "/analysis/run",
                                json={"study_id": study["id"]},
                            )
                        if resp.status_code == 201:
                            st.success("Analysis completed!")
                            st.rerun()
                        else:
                            st.error(f"Failed: {resp.json().get('detail', '')}")
                with bcol2:
                    if st.button("View Analyses", key=f"view_{study['id']}"):
                        a_resp = api_get(f"/analysis/study/{study['id']}")
                        if a_resp.status_code == 200:
                            for a in a_resp.json():
                                st.json(a)
    else:
        st.error("Failed to load studies")


def reports_page():
    st.header("Reports")

    # List recent reports by checking studies with reported/approved status
    resp = api_get("/images/studies?status=reported&limit=20")
    resp2 = api_get("/images/studies?status=approved&limit=20")

    studies = []
    if resp.status_code == 200:
        studies.extend(resp.json()["studies"])
    if resp2.status_code == 200:
        studies.extend(resp2.json()["studies"])

    if not studies:
        st.info("No reports found. Upload and analyze images first.")
        return

    for study in studies:
        r_resp = api_get(f"/reports/study/{study['id']}")
        if r_resp.status_code != 200:
            continue
        reports = r_resp.json()

        for report in reports:
            with st.expander(
                f"Report | Patient: {study['patient_id']} | {study['modality']} | "
                f"Status: {report['status']} | v{report['version']}"
            ):
                # Display report content
                st.subheader("Impression")
                st.write(report.get("impression", "N/A"))

                st.subheader("Findings")
                st.write(report.get("findings_narrative", "N/A"))

                if report.get("technique"):
                    st.subheader("Technique")
                    st.write(report["technique"])

                if report.get("recommendations"):
                    st.subheader("Recommendations")
                    st.write(report["recommendations"])

                st.divider()

                # Edit section
                if report["status"] in ("draft", "in_review"):
                    st.subheader("Edit Report")
                    with st.form(f"edit_{report['id']}"):
                        new_impression = st.text_area(
                            "Impression", value=report.get("impression", "")
                        )
                        new_findings = st.text_area(
                            "Findings", value=report.get("findings_narrative", "")
                        )
                        new_recs = st.text_area(
                            "Recommendations", value=report.get("recommendations", "")
                        )
                        change_reason = st.text_input("Change Reason")
                        save = st.form_submit_button("Save Changes")

                    if save:
                        update_resp = api_put(
                            f"/reports/{report['id']}",
                            json={
                                "impression": new_impression,
                                "findings_narrative": new_findings,
                                "recommendations": new_recs,
                                "change_reason": change_reason,
                            },
                        )
                        if update_resp.status_code == 200:
                            st.success("Report updated!")
                            st.rerun()

                # Approve button
                bcol1, bcol2 = st.columns(2)
                with bcol1:
                    if report["status"] != "approved":
                        if st.button("Approve Report", key=f"approve_{report['id']}"):
                            approve_resp = api_post(f"/reports/{report['id']}/approve")
                            if approve_resp.status_code == 200:
                                st.success("Report approved!")
                                st.rerun()
                with bcol2:
                    if st.button("Download PDF", key=f"pdf_{report['id']}"):
                        import httpx
                        pdf_resp = httpx.get(
                            f"{API_URL}/reports/{report['id']}/pdf",
                            headers=get_headers(),
                            timeout=30.0,
                        )
                        if pdf_resp.status_code == 200:
                            st.download_button(
                                "Save PDF",
                                data=pdf_resp.content,
                                file_name=f"report_{report['id']}.pdf",
                                mime="application/pdf",
                                key=f"dl_{report['id']}",
                            )


def feedback_stats_page():
    st.header("Feedback & AI Accuracy Statistics")

    col1, col2 = st.columns(2)
    with col1:
        modality = st.selectbox("Modality", ["All", "CR", "CT", "MR", "US", "RET"])
    with col2:
        days = st.slider("Days", 7, 365, 30)

    params = f"?days={days}"
    if modality != "All":
        params += f"&modality={modality}"

    resp = api_get(f"/feedback/stats{params}")
    if resp.status_code == 200:
        stats = resp.json()

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Feedbacks", stats["total_feedbacks"])
        with col2:
            st.metric("Correction Rate", f"{stats['correction_rate']:.1%}")
        with col3:
            st.metric("Miss Rate", f"{stats['miss_rate']:.1%}")
        with col4:
            st.metric("Severity Accuracy", f"{stats['severity_accuracy']:.1%}")

        if stats.get("by_modality"):
            st.subheader("By Modality")
            st.json(stats["by_modality"])

        if stats.get("by_provider"):
            st.subheader("By Provider")
            st.json(stats["by_provider"])
    else:
        st.info("No feedback data available yet.")


def admin_page():
    st.header("Administration")

    if st.session_state.user.get("role") != "admin":
        st.warning("Admin access required")
        return

    tab1, tab2 = st.tabs(["Users", "Audit Logs"])

    with tab1:
        resp = api_get("/auth/users")
        if resp.status_code == 200:
            users = resp.json()
            for user in users:
                st.write(
                    f"**{user['full_name']}** ({user['email']}) - "
                    f"Role: {user['role']} - Active: {user['is_active']}"
                )
        else:
            st.error("Could not load users")

    with tab2:
        resp = api_get("/audit/logs?limit=50")
        if resp.status_code == 200:
            logs = resp.json()
            for log in logs:
                st.write(
                    f"`{log['timestamp'][:19]}` | {log['action']} | "
                    f"User: {log.get('user_id', 'system')[:8] if log.get('user_id') else 'system'}... | "
                    f"{log.get('request_method', '')} {log.get('request_path', '')} -> {log.get('response_status', '')}"
                )
        else:
            st.error("Could not load audit logs")


# ---- Main ----
if st.session_state.token is None:
    login_page()
else:
    main_app()
