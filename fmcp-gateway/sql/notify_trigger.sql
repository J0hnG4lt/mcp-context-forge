-- Live cache invalidation: NOTIFY the data plane whenever a virtual server,
-- an upstream, or a server<->upstream link changes. Payload is the affected
-- virtual_server id, or '*' to flush everything (upstream/link changes can fan
-- out to many servers, so we flush broadly there).
--
-- The control plane also emits NOTIFY at the application layer; this trigger is
-- a belt-and-suspenders guarantee for direct DB edits.

CREATE OR REPLACE FUNCTION fmcp_notify_config() RETURNS trigger AS $$
DECLARE
    payload text;
BEGIN
    IF TG_TABLE_NAME = 'virtual_servers' THEN
        payload := COALESCE(NEW.id, OLD.id);
    ELSE
        payload := '*';
    END IF;
    PERFORM pg_notify('fmcp_config', payload);
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_vs_notify ON virtual_servers;
CREATE TRIGGER trg_vs_notify
    AFTER INSERT OR UPDATE OR DELETE ON virtual_servers
    FOR EACH ROW EXECUTE FUNCTION fmcp_notify_config();

DROP TRIGGER IF EXISTS trg_us_notify ON upstream_servers;
CREATE TRIGGER trg_us_notify
    AFTER INSERT OR UPDATE OR DELETE ON upstream_servers
    FOR EACH ROW EXECUTE FUNCTION fmcp_notify_config();

DROP TRIGGER IF EXISTS trg_su_notify ON server_upstreams;
CREATE TRIGGER trg_su_notify
    AFTER INSERT OR UPDATE OR DELETE ON server_upstreams
    FOR EACH ROW EXECUTE FUNCTION fmcp_notify_config();
