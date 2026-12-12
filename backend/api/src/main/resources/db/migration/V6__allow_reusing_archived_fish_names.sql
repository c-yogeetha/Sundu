DROP INDEX IF EXISTS uq_fish_tank_name_ci;

CREATE UNIQUE INDEX uq_fish_active_tank_name_ci
    ON fish(tank_id, lower(name))
    WHERE active = TRUE;
