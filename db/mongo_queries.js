// Demo queries for the voice agent collections (MongoDB).
// Run with:  mongosh "mongodb://127.0.0.1:27055/repair_service" db/mongo_queries.js

// 1) Collections and document counts
db.getCollectionNames().forEach(function (name) {
  print(name + ": " + db[name].countDocuments({}));
});

// 2) One saved call transcript document (visit 7, the price question)
printjson(db.call_transcripts.findOne({ visit_id: 7 }, { _id: 0 }));

// 3) One saved extracted-JSON document (visit 7)
printjson(db.extracted_details.find({ visit_id: 7 }, { _id: 0 }).sort({ created_at: -1 }).limit(1).toArray()[0]);

// 4) REQUIRED: query finding cases that were sent to a human team member
printjson(db.agent_decision_logs.find(
  { human_handoff: true },
  { _id: 0, visit_id: 1, agent: 1, action: 1, handoff_category: 1, reason: 1, created_at: 1 }
).sort({ created_at: -1 }).toArray());

// 5) Every saved call outcome at a glance
printjson(db.call_transcripts.find(
  {},
  { _id: 0, visit_id: 1, call_outcome: 1, handoff_category: 1, language: 1, llm_used: 1 }
).sort({ visit_id: 1 }).toArray());

// 6) All agent decisions for one visit, oldest first
printjson(db.agent_decision_logs.find(
  { visit_id: 5 }, { _id: 0, agent: 1, action: 1, reason: 1, human_handoff: 1 }
).sort({ created_at: 1 }).toArray());
