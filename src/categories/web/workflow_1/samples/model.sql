CREATE SCHEMA IF NOT EXISTS `paf` DEFAULT CHARACTER SET utf8;
use paf;




-- Drop keys for tables section -------------------------------------------------

ALTER TABLE t_in_invitaciones DROP PRIMARY KEY
;
ALTER TABLE t_in_invitaciones DROP KEY hash
;
ALTER TABLE t_in_invitaciones DROP KEY codigoPersonal
;
ALTER TABLE t_no_notificaciones DROP PRIMARY KEY
;
ALTER TABLE t_pl_postloginpopup DROP PRIMARY KEY
;
ALTER TABLE t_lm_loginmethods DROP PRIMARY KEY
;
ALTER TABLE t_apus_applicationsusers DROP PRIMARY KEY
;
ALTER TABLE t_ap_applications DROP PRIMARY KEY
;
ALTER TABLE t_bi_binarios DROP PRIMARY KEY
;
ALTER TABLE t_pa_parameters DROP PRIMARY KEY
;
ALTER TABLE t_lg_log DROP PRIMARY KEY
;
ALTER TABLE t_us_users DROP PRIMARY KEY
;
ALTER TABLE t_ro_roles DROP PRIMARY KEY
;


-- Drop indexes section -------------------------------------------------

DROP INDEX idx_in_isInactiva ON t_in_invitaciones
;
DROP INDEX idx_in_creado ON t_in_invitaciones
;
DROP INDEX idx_in_email ON t_in_invitaciones
;
DROP INDEX idx_in_hash ON t_in_invitaciones
;
DROP INDEX idx_in_pin ON t_in_invitaciones
;
DROP INDEX idx_in_id_application ON t_in_invitaciones
;
DROP INDEX idx_in_name ON t_in_invitaciones
;
DROP INDEX idx_in_kunnr ON t_in_invitaciones
;
DROP INDEX idx_in_emitido ON t_in_invitaciones
;
DROP INDEX idx_in_status ON t_in_invitaciones
;
DROP INDEX idx_in_revisado ON t_in_invitaciones
;
DROP INDEX idx_in_publicado ON t_in_invitaciones
;
DROP INDEX idx_in_id_user ON t_in_invitaciones
;
DROP INDEX idx_no_crt_date ON t_no_notificaciones
;
DROP INDEX idx_no_id_user ON t_no_notificaciones
;
DROP INDEX idx_no_isPendiente ON t_no_notificaciones
;
DROP INDEX idx_pl_date_first ON t_pl_postloginpopup
;
DROP INDEX idx_pl_date_last ON t_pl_postloginpopup
;
DROP INDEX idx_pl_id_binario ON t_pl_postloginpopup
;
DROP INDEX apus_idx_user_application ON t_apus_applicationsusers
;
DROP INDEX apus_idx_url_application ON t_apus_applicationsusers
;
DROP INDEX apus_idx_current_state_EXTRA ON t_apus_applicationsusers
;
DROP INDEX ap_idx_name ON t_ap_applications
;
DROP INDEX idx_id_propietario ON t_bi_binarios
;
DROP INDEX idx_bi_created ON t_bi_binarios
;
DROP INDEX idx_lg_origen ON t_lg_log
;
DROP INDEX us_idx_id_role ON t_us_users
;
DROP INDEX us_idx_name ON t_us_users
;
DROP INDEX us_idx_ref_id_user ON t_us_users
;
DROP INDEX ro_idx_name ON t_ro_roles
;
DROP INDEX ro_idx_crt_date ON t_ro_roles
;
DROP INDEX ro_idx_is_admin ON t_ro_roles
;

-- Drop views section --------------------------------------------------- 

DROP VIEW v_in_rtv_invitaciones
;
DROP VIEW v_no_rtv_notificaciones
;
DROP VIEW v_pl_rtv_postloginpopup
;
DROP VIEW v_ap_rtv_applications
;
DROP VIEW v_lm_rtv_loginmethods
;
DROP VIEW v_apus_rtv_applicationsusers
;
DROP VIEW v_bi_rtv_binarios
;
DROP VIEW v_pa_rtv_parameters
;
DROP VIEW v_lg_rtv_log
;
DROP VIEW v_us_rtv_users
;
DROP VIEW v_ro_rtv_roles
;

-- Drop tables section ---------------------------------------------------

DROP TABLE t_in_invitaciones
;
DROP TABLE t_no_notificaciones
;
DROP TABLE t_pl_postloginpopup
;
DROP TABLE t_lm_loginmethods
;
DROP TABLE t_apus_applicationsusers
;
DROP TABLE t_ap_applications
;
DROP TABLE t_bi_binarios
;
DROP TABLE t_pa_parameters
;
DROP TABLE t_lg_log
;
DROP TABLE t_us_users
;
DROP TABLE t_ro_roles
;

-- Create tables section -------------------------------------------------

-- Table t_ro_roles

CREATE TABLE t_ro_roles
(
  id_role Varchar(50) NOT NULL DEFAULT '',
  name Char(200) DEFAULT '',
  crt_date Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd hh:mm:ss',
  is_admin Char(1) DEFAULT ''
  COMMENT 'Todas las capacidades.',
  is_service Char(1) DEFAULT ''
  COMMENT 'Todas las capacidades de gestión.',
  is_limited Char(1) DEFAULT ''
  COMMENT 'Ocultar las acciones en ADD, CHG.',
  json Longtext
)
;

ALTER TABLE t_ro_roles ADD PRIMARY KEY (id_role)
;

CREATE INDEX ro_idx_name ON t_ro_roles (name)
;

CREATE INDEX ro_idx_crt_date ON t_ro_roles (crt_date)
;

CREATE INDEX ro_idx_is_admin ON t_ro_roles (is_admin)
;

-- Table t_us_users

CREATE TABLE t_us_users
(
  id_user Varchar(50) NOT NULL DEFAULT '',
  ref_id_user Varchar(50) DEFAULT '',
  id_role Varchar(50) DEFAULT '',
  name Varchar(256) DEFAULT '',
  email Varchar(256) DEFAULT '',
  password Varchar(256) DEFAULT '',
  isLegalAccepted Char(1) DEFAULT '',
  crt_date Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd hh:mm:ss',
  json Longtext
)
;

ALTER TABLE t_us_users ADD PRIMARY KEY (id_user)
;

CREATE INDEX us_idx_id_role ON t_us_users (id_role)
;

CREATE INDEX us_idx_name ON t_us_users (name)
;

CREATE INDEX us_idx_ref_id_user ON t_us_users (ref_id_user)
;

-- Table t_lg_log

CREATE TABLE t_lg_log
(
  linea Serial NOT NULL,
  fechaHora Varchar(20) DEFAULT '',
  origen Varchar(256) DEFAULT '',
  texto_1 Longtext DEFAULT NULL,
  texto_2 Longtext DEFAULT NULL
)
;

ALTER TABLE t_lg_log ADD PRIMARY KEY (linea)
;

CREATE INDEX idx_lg_origen ON t_lg_log (origen)
;

-- Table t_pa_parameters

CREATE TABLE t_pa_parameters
(
  pa_group_id Varchar(50) NOT NULL DEFAULT ''
  COMMENT '"COMMON", "AREA01","AREA02", etc...',
  pa_id Varchar(50) NOT NULL DEFAULT '',
  value Longtext DEFAULT NULL,
  json Longtext DEFAULT NULL
)
  COMMENT = 'System parameters'
;

ALTER TABLE t_pa_parameters ADD PRIMARY KEY (pa_group_id,pa_id)
;

-- Table t_bi_binarios

CREATE TABLE t_bi_binarios
(
  id_binario Varchar(20) NOT NULL DEFAULT '',
  created Varchar(50) DEFAULT '',
  exported Varchar(50) DEFAULT '',
  name Varchar(100) DEFAULT '',
  domain Varchar(50) DEFAULT '',
  id_propietario Varchar(50) DEFAULT '',
  mime_type_prefix Text
  COMMENT 'data:image/jpeg;base64, data:application/pdf;base64',
  base64 Longtext DEFAULT NULL,
  isBorrado Char(1) DEFAULT ''
  COMMENT 'borrado: distinto de blanco.',
  json Longtext
)
;

ALTER TABLE t_bi_binarios ADD PRIMARY KEY (id_binario)
;

CREATE INDEX idx_id_propietario ON t_bi_binarios (id_propietario)
;

CREATE INDEX idx_bi_created ON t_bi_binarios (created)
;

-- Table t_ap_applications

CREATE TABLE t_ap_applications
(
  id_application Varchar(50) NOT NULL DEFAULT '',
  name Varchar(256) DEFAULT '',
  states Longtext
  COMMENT '{"steps":["11","12","00"],"00":"Accesible","10":"Oculto","20":"Deshabilitado","11":"Oculto, por aceptar","12":"Oculto, por activar","21":"Deshabilitado, por aceptar","22":"Deshabilitado, por activar"}',
  json Longtext
  COMMENT 'Datos por omisión para acceso al sistema.'
)
;

ALTER TABLE t_ap_applications ADD PRIMARY KEY (id_application)
;

CREATE INDEX ap_idx_name ON t_ap_applications (name)
;

-- Table t_apus_applicationsusers

CREATE TABLE t_apus_applicationsusers
(
  id_application Varchar(50) NOT NULL DEFAULT '',
  id_user Varchar(50) NOT NULL DEFAULT '',
  id_method Varchar(50) DEFAULT '',
  current_state Varchar(20) DEFAULT '',
  current_state_EXTRA Varchar(256) DEFAULT ''
  COMMENT 'Dato de expansión de current_state.',
  remote_user Varchar(50) DEFAULT '',
  remote_password Varchar(50) DEFAULT '',
  remote_url_token Varchar(256) DEFAULT ''
  COMMENT 'URL para obtener token para este usuario de aplicación remota.',
  remote_url Varchar(256) DEFAULT ''
  COMMENT 'Home para este usuario de aplicación remota.',
  json Longtext
)
;

ALTER TABLE t_apus_applicationsusers ADD PRIMARY KEY (id_user,id_application)
;

CREATE INDEX apus_idx_user_application ON t_apus_applicationsusers (remote_user)
;

CREATE INDEX apus_idx_url_application ON t_apus_applicationsusers (remote_url)
;

CREATE INDEX apus_idx_current_state_EXTRA ON t_apus_applicationsusers (current_state_EXTRA)
;

-- Table t_lm_loginmethods

CREATE TABLE t_lm_loginmethods
(
  id_method Varchar(50) NOT NULL DEFAULT '',
  name Varchar(256) DEFAULT ''
)
;

ALTER TABLE t_lm_loginmethods ADD PRIMARY KEY (id_method)
;

-- Table t_pl_postloginpopup

CREATE TABLE t_pl_postloginpopup
(
  id_user Varchar(50) NOT NULL DEFAULT '',
  id_binario Varchar(20) DEFAULT '',
  date_first Varchar(20) DEFAULT '',
  date_last Varchar(20) DEFAULT '',
  count_max Bigint,
  count Bigint,
  json Longtext
)
;

ALTER TABLE t_pl_postloginpopup ADD PRIMARY KEY (id_user)
;

CREATE INDEX idx_pl_date_first ON t_pl_postloginpopup (date_first)
;

CREATE INDEX idx_pl_date_last ON t_pl_postloginpopup (date_last)
;

CREATE INDEX idx_pl_id_binario ON t_pl_postloginpopup (id_binario)
;

-- Table t_no_notificaciones

CREATE TABLE t_no_notificaciones
(
  id_notificacion Varchar(50) NOT NULL DEFAULT '',
  crt_date Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd hh:mm:ss',
  id_user Varchar(50) DEFAULT '',
  isPendiente Char(1) DEFAULT ''
  COMMENT 'Si vacío se ha leído.',
  texto Longtext DEFAULT NULL,
  json Longtext
)
;

ALTER TABLE t_no_notificaciones ADD PRIMARY KEY (id_notificacion)
;

CREATE INDEX idx_no_crt_date ON t_no_notificaciones (crt_date)
;

CREATE INDEX idx_no_id_user ON t_no_notificaciones (id_user)
;

CREATE INDEX idx_no_isPendiente ON t_no_notificaciones (isPendiente)
;

-- Table t_in_invitaciones

CREATE TABLE t_in_invitaciones
(
  id_invitacion Varchar(50) NOT NULL DEFAULT '',
  isInactiva Char(1) DEFAULT ''
  COMMENT '''X'' es inactiva.',
  status Varchar(20) DEFAULT ''
  COMMENT '"", "ENVIADA", "CONFIRMADA", "REVISADA", "PUBLICADA".',
  creado Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd mm:mm:ss',
  emitido Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd hh:mm:ss',
  revisado Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd hh:mm:ss',
  publicado Varchar(20) DEFAULT ''
  COMMENT 'yyyy-MM-dd hh:mm:ss',
  kunnr Varchar(20) DEFAULT '',
  name Varchar(256) DEFAULT '',
  email Varchar(50) DEFAULT '',
  id_application Varchar(50) DEFAULT '',
  id_user Varchar(50) DEFAULT '',
  hash Varchar(50) NOT NULL DEFAULT '',
  pin Varchar(20) NOT NULL DEFAULT '',
  data1 Longtext,
  data2 Longtext
)
;

ALTER TABLE t_in_invitaciones ADD PRIMARY KEY (id_invitacion)
;

ALTER TABLE t_in_invitaciones ADD UNIQUE hash (hash)
;

ALTER TABLE t_in_invitaciones ADD UNIQUE codigoPersonal (pin)
;

CREATE INDEX idx_in_isInactiva ON t_in_invitaciones (isInactiva)
;

CREATE INDEX idx_in_creado ON t_in_invitaciones (creado)
;

CREATE INDEX idx_in_email ON t_in_invitaciones (email)
;

CREATE INDEX idx_in_hash ON t_in_invitaciones (hash)
;

CREATE INDEX idx_in_pin ON t_in_invitaciones (pin)
;

CREATE INDEX idx_in_id_application ON t_in_invitaciones (id_application)
;

CREATE INDEX idx_in_name ON t_in_invitaciones (name)
;

CREATE INDEX idx_in_kunnr ON t_in_invitaciones (kunnr)
;

CREATE INDEX idx_in_emitido ON t_in_invitaciones (emitido)
;

CREATE INDEX idx_in_status ON t_in_invitaciones (status)
;

CREATE INDEX idx_in_revisado ON t_in_invitaciones (revisado)
;

CREATE INDEX idx_in_publicado ON t_in_invitaciones (publicado)
;

CREATE INDEX idx_in_id_user ON t_in_invitaciones (id_user)
;

-- Create views section -------------------------------------------------

CREATE VIEW v_ro_rtv_roles AS
SELECT a.id_role, a.name, a.crt_date, a.is_admin, a.is_service, a.is_limited, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_ro_roles a
;

CREATE VIEW v_us_rtv_users AS
SELECT a.id_user, a.ref_id_user, c.name AS us_ref_name, a.id_role, b.name AS ro_name, b.is_admin AS ro_is_admin, b.is_service AS ro_is_service, b.is_limited AS ro_is_limited, b.crt_date AS ro_crt_date, a.name, a.email, a.password, a.isLegalAccepted, a.crt_date, a.json
FROM  t_us_users a

 LEFT JOIN t_ro_roles b
        ON b.id_role = a.id_role

 LEFT JOIN t_us_users c
        ON c.id_user = a.ref_id_user

;

CREATE VIEW v_lg_rtv_log AS
SELECT a.linea, a.fechaHora, a.origen, a.texto_1, a.texto_2
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_lg_log a
;

CREATE VIEW v_pa_rtv_parameters AS
SELECT a.pa_group_id, a.pa_id, a.value, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_pa_parameters a
;

CREATE VIEW v_bi_rtv_binarios AS
SELECT a.id_binario, a.created, a.exported, a.name, a.domain, a.id_propietario, a.mime_type_prefix, a.base64, a.isBorrado, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_bi_binarios a
;

CREATE VIEW v_apus_rtv_applicationsusers AS
SELECT a.id_application, b.name AS ap_name, b.states AS ap_states, a.id_user, c.name AS us_name, a.id_method, d.name AS lm_name, a.current_state, a.current_state_EXTRA, a.remote_user, a.remote_password, a.remote_url_token, a.remote_url, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_apus_applicationsusers a

 LEFT JOIN t_ap_applications b
        ON b.id_application = a.id_application

 LEFT JOIN t_us_users c
        ON c.id_user = a.id_user

 LEFT JOIN t_lm_loginmethods d
        ON d.id_method = a.id_method
;

CREATE VIEW v_lm_rtv_loginmethods AS
SELECT a.id_method, a.name
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_lm_loginmethods a
;

CREATE VIEW v_ap_rtv_applications AS
SELECT a.id_application, a.name, a.states, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_ap_applications a
;

CREATE VIEW v_pl_rtv_postloginpopup AS
SELECT a.id_user, b.name AS us_name, a.id_binario, c.name AS bi_name, a.date_first, a.date_last, a.count_max, a.count, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_pl_postloginpopup a

 LEFT JOIN t_us_users b
        ON b.id_user = a.id_user

 LEFT JOIN t_bi_binarios c
        ON c.id_binario = a.id_binario
;

CREATE VIEW v_no_rtv_notificaciones AS
SELECT a.id_notificacion, a.crt_date, a.id_user, b.name AS us_name, b.id_role AS us_id_role, a.isPendiente, a.texto, a.json
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_no_notificaciones a

 LEFT JOIN t_us_users b
        ON b.id_user = a.id_user
;

CREATE VIEW v_in_rtv_invitaciones AS
SELECT a.id_invitacion, a.isInactiva, a.status, a.creado, a.emitido, a.revisado, a.publicado, a.kunnr, a.name, a.email, a.id_application, b.name AS ap_name, a.id_user, c.name AS us_name, a.hash, a.pin, a.data1, a.data2
FROM 


-- COD.AUTOGENERADO. Para fijarlo copiar en el apartado 'Notes'...

 t_in_invitaciones a

 LEFT JOIN t_ap_applications b
        ON b.id_application = a.id_application

 LEFT JOIN t_us_users c
        ON c.id_user = a.id_user
;

