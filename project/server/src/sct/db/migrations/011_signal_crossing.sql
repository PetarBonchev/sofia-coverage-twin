-- core/data/road-network rule 5: signalled pedestrian crossings get their own type (Q2).
ALTER TABLE data.road_node DROP CONSTRAINT road_node_node_type_check;
ALTER TABLE data.road_node ADD CONSTRAINT road_node_node_type_check
    CHECK (node_type IN ('traffic_signals', 'roundabout', 'signal_crossing', 'crossing', 'intersection', 'none'));
