import { useCallback, useEffect, useState } from "react";

import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import Modal from "../components/common/Modal";
import Pagination from "../components/common/Pagination";
import TableSearch from "../components/common/TableSearch";
import { matchesSearch } from "../components/common/searchUtils";
import OpportunityForm from "../components/placement/OpportunityForm";
import OpportunityTable from "../components/placement/OpportunityTable";
import ReceivedApplication from "../components/placement/ReceivedApplication";
import { APPLICATION_STATUSES, STATUS_LABELS } from "../components/placement/placementUtils";

import { placementsApi } from "../services/api";
import { refreshBadges } from "../utils/events";
import usePagination from "../utils/usePagination";
import useScrollToForm from "../utils/useScrollToForm";

// Admin side of the placement module: post internships and decide on the applications received.
export default function AdminPlacements() {
    const [opportunities, setOpportunities] = useState([]);
    const [applications, setApplications] = useState([]);
    const [departments, setDepartments] = useState([]);
    const [editing, setEditing] = useState(null);
    const [query, setQuery] = useState("");
    const [opportunityFilter, setOpportunityFilter] = useState("");
    const [statusFilter, setStatusFilter] = useState("");
    const [applicationsRef, scrollToApplications] = useScrollToForm();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const loadData = useCallback(
        () =>
            Promise.all([placementsApi.opportunities(), placementsApi.received(), placementsApi.departments()])
                .then(([o, a, d]) => {
                    setOpportunities(o);
                    setApplications(a);
                    setDepartments(d);
                })
                .catch((err) => setError(err.message))
                .finally(() => setLoading(false)),
        []
    );

    useEffect(() => {
        loadData();
    }, [loadData]);

    // Shared by the add form and the edit pop-up: `editing` is set only while the pop-up is open.
    const save = async (values) => {
        try {
            if (editing) {
                await placementsApi.update(editing.id, values);
            } else {
                await placementsApi.create(values);
            }
            alert(editing ? "Internship Updated Successfully!" : "Internship Added Successfully!");
            setEditing(null);
            await loadData();
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        }
    };

    const remove = async (opportunity) => {
        const warning = opportunity.applicationCount
            ? ` This also deletes its ${opportunity.applicationCount} application(s).`
            : "";
        if (!window.confirm(`Delete "${opportunity.title}" at ${opportunity.company}?${warning}`)) return;
        try {
            await placementsApi.remove(opportunity.id);
            refreshBadges();
            if (editing?.id === opportunity.id) setEditing(null);
            if (opportunityFilter === String(opportunity.id)) setOpportunityFilter("");
            await loadData();
        } catch (err) {
            alert(err.message);
        }
    };

    const review = async (id, decision) => {
        try {
            await placementsApi.review(id, decision);
            refreshBadges();
            await loadData();
        } catch (err) {
            alert(err.message);
        }
    };

    const viewApplications = (opportunity) => {
        setOpportunityFilter(String(opportunity.id));
        setStatusFilter("");
        scrollToApplications();
    };

    const shownApplications = applications.filter(
        (a) =>
            (!opportunityFilter || a.opportunityId === Number(opportunityFilter)) &&
            (!statusFilter || a.status === statusFilter)
    );
    const pending = applications.filter((a) => a.status === "pending").length;
    const page = usePagination(shownApplications, `${opportunityFilter}|${statusFilter}`, 10);

    return (
        <div className="dashboard">
            <Sidebar />

            <div className="main-content">
                <Navbar />

                <div className="content">
                    <div className="page-header">
                        <h1>Placement Management</h1>
                        <p>Post internship opportunities and review the applications received from eligible students.</p>
                    </div>

                    {loading ? (
                        <p className="loading-text">Loading placements...</p>
                    ) : error ? (
                        <p className="loading-text">{error}</p>
                    ) : (
                        <>
                            <div className="card">
                                <div className="table-header">
                                    <h2>Internship Opportunities</h2>
                                </div>
                                <TableSearch
                                    value={query}
                                    onChange={setQuery}
                                    placeholder="Find internships by title, company or location"
                                />
                                <OpportunityTable
                                    opportunities={opportunities.filter((o) =>
                                        matchesSearch(o, query, ["title", "company", "location"])
                                    )}
                                    onEdit={setEditing}
                                    onDelete={remove}
                                    onViewApplications={viewApplications}
                                />
                            </div>

                            <div className="card">
                                <OpportunityForm departments={departments} onSave={save} />
                            </div>

                            {editing && (
                                <Modal label={`Edit ${editing.title}`} wide onClose={() => setEditing(null)}>
                                    <OpportunityForm
                                        key={editing.id}
                                        editing={editing}
                                        departments={departments}
                                        onSave={save}
                                        onCancel={() => setEditing(null)}
                                    />
                                </Modal>
                            )}

                            <div className="card" ref={applicationsRef}>
                                <div className="table-header">
                                    <h2>Applications Received</h2>
                                </div>
                                <p className="placement-muted">
                                    {applications.length} in total, {pending} waiting for a decision.
                                </p>

                                <div className="placement-filters">
                                    <select aria-label="Filter by internship" value={opportunityFilter}
                                        onChange={(e) => setOpportunityFilter(e.target.value)}>
                                        <option value="">All internships</option>
                                        {opportunities.map((o) => (
                                            <option key={o.id} value={o.id}>{o.title} · {o.company}</option>
                                        ))}
                                    </select>
                                    <select aria-label="Filter by status" value={statusFilter}
                                        onChange={(e) => setStatusFilter(e.target.value)}>
                                        <option value="">All statuses</option>
                                        {APPLICATION_STATUSES.map((s) => (
                                            <option key={s} value={s}>{STATUS_LABELS[s]}</option>
                                        ))}
                                    </select>
                                </div>

                                {shownApplications.length > 0 ? (
                                    <ul className="placement-list">
                                        {page.rows.map((a) => (
                                            <ReceivedApplication key={a.id} application={a} onReview={review} />
                                        ))}
                                    </ul>
                                ) : (
                                    <p className="placement-muted">No applications to show.</p>
                                )}
                                <Pagination view={page} />
                            </div>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
