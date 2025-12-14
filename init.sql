-- init.sql
CREATE DATABASE backend_db;
CREATE DATABASE auth_db;
-- DO $$
-- BEGIN
--     IF NOT EXISTS (SELECT FROM pg_database WHERE datname = 'auth_db') THEN
       
--     END IF;
    
--     IF NOT EXISTS (SELECT FROM pg_database WHERE datname = 'backend_db') THEN
        
--     END IF;
-- END
-- $$;