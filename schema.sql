PRAGMA foreign_keys = ON;

CREATE TABLE traditions (
    code TEXT PRIMARY KEY,
    name_ko TEXT NOT NULL,
    name_en TEXT NOT NULL,
    description TEXT
);

CREATE TABLE body_regions (
    code TEXT PRIMARY KEY,
    parent_code TEXT REFERENCES body_regions(code),
    name_ko TEXT NOT NULL,
    name_en TEXT NOT NULL,
    region_level INTEGER NOT NULL CHECK (region_level >= 0)
);

CREATE TABLE body_views (
    code TEXT PRIMARY KEY,
    name_ko TEXT NOT NULL,
    name_en TEXT NOT NULL,
    coordinate_system TEXT NOT NULL DEFAULT 'normalized_2d',
    aspect_ratio REAL NOT NULL CHECK (aspect_ratio > 0.0),
    landmarks_json TEXT NOT NULL DEFAULT '{}',
    description TEXT
);

CREATE TABLE meridians (
    code TEXT PRIMARY KEY,
    tradition_code TEXT NOT NULL REFERENCES traditions(code),
    symbol TEXT NOT NULL,
    name_ko TEXT NOT NULL,
    name_hanja TEXT,
    name_en TEXT,
    organ_system TEXT,
    standard_point_count INTEGER CHECK (standard_point_count IS NULL OR standard_point_count >= 0),
    corresponding_meridian_code TEXT REFERENCES meridians(code),
    flow_description TEXT
);

CREATE TABLE acupoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    tradition_code TEXT NOT NULL REFERENCES traditions(code),
    meridian_code TEXT NOT NULL REFERENCES meridians(code),
    region_code TEXT NOT NULL REFERENCES body_regions(code),
    name_ko TEXT NOT NULL,
    name_hanja TEXT,
    name_en TEXT,
    aliases_json TEXT NOT NULL DEFAULT '[]',
    is_key_point INTEGER NOT NULL DEFAULT 0 CHECK (is_key_point IN (0, 1)),
    anatomical_location TEXT NOT NULL,
    location_method TEXT,
    proportional_measure TEXT,
    stimulation_method TEXT,
    cautions TEXT,
    summary TEXT NOT NULL
);

CREATE TABLE point_coordinates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    view_code TEXT NOT NULL REFERENCES body_views(code),
    x REAL NOT NULL CHECK (x >= 0.0 AND x <= 1.0),
    y REAL NOT NULL CHECK (y >= 0.0 AND y <= 1.0),
    z REAL,
    side TEXT NOT NULL DEFAULT 'bilateral' CHECK (side IN ('bilateral', 'midline', 'left', 'right')),
    precision TEXT NOT NULL DEFAULT 'approximate' CHECK (precision IN ('exact', 'approximate', 'zone')),
    zone_polygon_json TEXT,
    anchor_landmark TEXT,
    UNIQUE (acupoint_id, view_code, side)
);

CREATE TABLE symptoms (
    code TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    name_ko TEXT NOT NULL,
    name_en TEXT,
    keywords_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE acupoint_effects (
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    symptom_code TEXT NOT NULL REFERENCES symptoms(code),
    relevance INTEGER NOT NULL CHECK (relevance BETWEEN 1 AND 3),
    efficacy_detail TEXT NOT NULL,
    PRIMARY KEY (acupoint_id, symptom_code)
);

CREATE TABLE point_correspondences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_point_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    target_point_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    relation_type TEXT NOT NULL CHECK (relation_type IN ('kht_equivalent', 'organ_reflex', 'synergistic_pair', 'near_acupoint')),
    target_organ_or_area TEXT,
    note TEXT,
    UNIQUE (source_point_id, target_point_id, relation_type),
    CHECK (source_point_id != target_point_id)
);

-- Knowledge graph & clinical enrichment tables (AcuKG / WHO / Prescriptions)
CREATE TABLE acupoint_indications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    indication_en TEXT NOT NULL,
    indication_ko TEXT,
    source TEXT NOT NULL DEFAULT 'AcuKG',
    UNIQUE (acupoint_id, indication_en)
);

CREATE TABLE acupoint_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    action_verb TEXT NOT NULL,
    target TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'AcuKG',
    UNIQUE (acupoint_id, action_verb, target)
);

CREATE TABLE anatomical_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    relation_type TEXT NOT NULL CHECK (relation_type IN ('located_near', 'part_of', 'direction_of', 'distance_of')),
    relation_detail TEXT NOT NULL,
    anatomy_name TEXT NOT NULL,
    uberon_code TEXT,
    snomed_ct_code TEXT
);

CREATE TABLE pubmed_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    mesh_term TEXT NOT NULL,
    mesh_id TEXT,
    pmid_count INTEGER NOT NULL CHECK (pmid_count >= 1),
    pmids_json TEXT NOT NULL DEFAULT '[]',
    UNIQUE (acupoint_id, mesh_term)
);

CREATE TABLE prescriptions (
    code TEXT PRIMARY KEY,
    tradition_code TEXT REFERENCES traditions(code),
    name_ko TEXT NOT NULL,
    name_en TEXT,
    target_symptoms_json TEXT NOT NULL DEFAULT '[]',
    description TEXT NOT NULL,
    protocol TEXT,
    cautions TEXT
);

CREATE TABLE prescription_points (
    prescription_code TEXT NOT NULL REFERENCES prescriptions(code) ON DELETE CASCADE,
    acupoint_id INTEGER NOT NULL REFERENCES acupoints(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT '주혈',
    order_index INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (prescription_code, acupoint_id)
);

CREATE INDEX idx_body_regions_parent ON body_regions(parent_code);
CREATE INDEX idx_meridians_tradition ON meridians(tradition_code);
CREATE INDEX idx_acupoints_tradition ON acupoints(tradition_code);
CREATE INDEX idx_acupoints_meridian ON acupoints(meridian_code);
CREATE INDEX idx_acupoints_region ON acupoints(region_code);
CREATE INDEX idx_point_coordinates_view ON point_coordinates(view_code);
CREATE INDEX idx_point_coordinates_point ON point_coordinates(acupoint_id);
CREATE INDEX idx_acupoint_effects_symptom ON acupoint_effects(symptom_code, relevance DESC);
CREATE INDEX idx_correspondences_source ON point_correspondences(source_point_id);
CREATE INDEX idx_correspondences_target ON point_correspondences(target_point_id);
CREATE INDEX idx_indications_point ON acupoint_indications(acupoint_id);
CREATE INDEX idx_indications_en ON acupoint_indications(indication_en);
CREATE INDEX idx_actions_point ON acupoint_actions(acupoint_id);
CREATE INDEX idx_anatomy_point ON anatomical_relations(acupoint_id);
CREATE INDEX idx_anatomy_uberon ON anatomical_relations(uberon_code);
CREATE INDEX idx_anatomy_name ON anatomical_relations(anatomy_name);
CREATE INDEX idx_pubmed_point ON pubmed_evidence(acupoint_id);
CREATE INDEX idx_rx_points_point ON prescription_points(acupoint_id);
