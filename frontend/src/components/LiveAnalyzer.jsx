import React, { useState } from "react";
import { Cpu, Lock, Sparkles } from "lucide-react";

const SAMPLE_INPUTS = [
  {
    label: "Hindi + Synthetic PII (Energy)",
    district: "Morena",
    block: "Ambah",
    lat: 26.7068,
    lon: 78.2266,
    phone: "9826012345",
    text: "मेरा नाम रामप्रसाद यादव है, मोबाइल 9826012345, आधार 4512 8899 1122। ग्राम पिपरिया में पिछले 6 दिनों से 25 KVA ट्रांसफार्मर जला हुआ है और सिंचाई बंद है।",
  },
  {
    label: "Hinglish (PHE Drinking Water)",
    district: "Sagar",
    block: "Khurai",
    lat: 24.0419,
    lon: 78.3282,
    phone: "9893044556",
    text: "Ward 11 Subhash Colony me Nal Jal Yojana ki pipeline leakage se ganda badbudar pani aa raha hai, aur handpump kharab hai.",
  },
  {
    label: "English (Social Justice Pension)",
    district: "Shahdol",
    block: "Shahdol",
    lat: 23.2974,
    lon: 81.3616,
    phone: "9755099887",
    text: "Old-age pension halted for 3 months due to Samagra ID and NPCI Aadhaar seeding mismatch at cooperative bank.",
  },
];

export default function LiveAnalyzer({ onAnalyze }) {
  const [text, setText] = useState(SAMPLE_INPUTS[0].text);
  const [district, setDistrict] = useState(SAMPLE_INPUTS[0].district);
  const [block, setBlock] = useState(SAMPLE_INPUTS[0].block);
  const [lat, setLat] = useState(SAMPLE_INPUTS[0].lat);
  const [lon, setLon] = useState(SAMPLE_INPUTS[0].lon);
  const [phone, setPhone] = useState(SAMPLE_INPUTS[0].phone);
  const [repeatCount, setRepeatCount] = useState(2);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function runTest(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await onAnalyze({
        raw_text: text,
        district_name: district,
        block_name: block,
        latitude: Number(lat),
        longitude: Number(lon),
        citizen_phone_optional: phone,
        repeat_count: Number(repeatCount),
      });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        <div className="flex items-center gap-2">
          <Cpu className="w-5 h-5 text-gov-navy" />
          <div>
            <h3 className="text-base font-semibold text-slate-900">Live Bilingual Grievance Triage</h3>
            <p className="text-xs text-slate-500">
              Test PII scrubbing, Hindi/Hinglish/English NLP, routing, and duplicate matching.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {SAMPLE_INPUTS.map((s) => (
            <button
              key={s.label}
              type="button"
              onClick={() => {
                setText(s.text);
                setDistrict(s.district);
                setBlock(s.block);
                setLat(s.lat);
                setLon(s.lon);
                setPhone(s.phone);
              }}
              className="text-[11px] bg-slate-100 hover:bg-slate-200 text-slate-800 px-2.5 py-1 rounded border border-slate-300"
            >
              Load: {s.label}
            </button>
          ))}
        </div>

        <form onSubmit={runTest} className="space-y-3 text-xs">
          <div>
            <label className="block font-semibold mb-1">Grievance Text (Hindi / Hinglish / English)</label>
            <textarea
              rows={4}
              value={text}
              onChange={(e) => setText(e.target.value)}
              className="w-full border border-slate-300 rounded-lg p-2.5"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold mb-1">District</label>
              <input value={district} onChange={(e) => setDistrict(e.target.value)} className="w-full border rounded p-2" />
            </div>
            <div>
              <label className="block font-semibold mb-1">Block</label>
              <input value={block} onChange={(e) => setBlock(e.target.value)} className="w-full border rounded p-2" />
            </div>
            <div>
              <label className="block font-semibold mb-1">Caller Phone (Hashed Only)</label>
              <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full border rounded p-2" />
            </div>
            <div>
              <label className="block font-semibold mb-1">Repeat Call Count</label>
              <input type="number" min={1} max={10} value={repeatCount} onChange={(e) => setRepeatCount(e.target.value)} className="w-full border rounded p-2" />
            </div>
          </div>

          {error && <div className="text-red-700 bg-red-50 p-2 rounded">{error}</div>}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 rounded-lg bg-gov-navy text-white font-semibold hover:bg-slate-800 inline-flex items-center justify-center gap-2"
          >
            <Sparkles className="w-4 h-4" />
            {loading ? "Running NLP Pipeline..." : "Run Privacy-Safe AI Triage"}
          </button>
        </form>
      </div>

      <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        {!result ? (
          <div className="h-full flex items-center justify-center text-xs text-slate-400 py-16">
            Submit a sample bilingual complaint on the left to inspect PII masking, classification explainability, and duplicate matching.
          </div>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
              <div className="flex items-center justify-between font-semibold text-emerald-900 mb-1">
                <span className="flex items-center gap-1.5">
                  <Lock className="w-3.5 h-3.5" />
                  Stage 1: Automated PII Scrubbing ({result.pii_redaction_count} tokens masked)
                </span>
                <span>Lang: {result.language_detected}</span>
              </div>
              <p className="text-slate-800">{result.redacted_text}</p>
              <p className="mt-1 font-mono text-[10px] text-slate-500">
                Salted Token Hash: {result.citizen_token_hash}
              </p>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="p-3 bg-slate-50 border rounded-lg">
                <div className="text-slate-500">Predicted Dept</div>
                <div className="text-sm font-bold text-gov-navy">{result.predicted_department}</div>
              </div>
              <div className="p-3 bg-slate-50 border rounded-lg">
                <div className="text-slate-500">Confidence</div>
                <div className="text-sm font-bold text-emerald-700">{(result.confidence * 100).toFixed(1)}%</div>
              </div>
              <div className="p-3 bg-slate-50 border rounded-lg">
                <div className="text-slate-500">Urgency</div>
                <div className="text-sm font-bold text-amber-700">{result.urgency_level}</div>
              </div>
            </div>

            <div className="p-3 bg-blue-50/70 border border-blue-200 rounded-lg">
              <div className="font-semibold text-blue-950 mb-1">Explainable Classification Rationale</div>
              <p className="text-slate-700">{result.classification_explanation}</p>
            </div>

            <div>
              <div className="font-semibold text-slate-800 mb-1.5">
                Nearest Spatio-Temporal Semantic Matches ({result.nearest_duplicates.length})
              </div>
              {result.nearest_duplicates.length === 0 ? (
                <p className="text-slate-500">No close semantic duplicates found within 45 km.</p>
              ) : (
                <div className="space-y-1.5">
                  {result.nearest_duplicates.map((m) => (
                    <div key={m.grievance_id} className="p-2 border rounded bg-slate-50">
                      <div className="font-semibold">
                        {m.grievance_id} • {m.district_name}/{m.block_name} • Sim {(m.semantic_similarity * 100).toFixed(1)}% ({m.geo_distance_km} km)
                      </div>
                      <div className="text-slate-600">{m.snippet}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {result.advisory_recommendation && (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg">
                <div className="font-semibold text-amber-950">
                  Linked Preventive Recommendation ({result.advisory_recommendation.recommendation_id})
                </div>
                <div className="font-medium text-slate-900 mt-0.5">{result.advisory_recommendation.title}</div>
                <p className="text-slate-700 mt-1">{result.advisory_recommendation.recommended_action}</p>
              </div>
            )}

            <p className="text-[11px] text-slate-500 italic">{result.governance_notice}</p>
          </div>
        )}
      </div>
    </div>
  );
}
