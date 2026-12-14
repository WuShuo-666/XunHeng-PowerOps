-- 巡衡数据库结构。可在独立的空 MySQL 数据库执行，外键检查保持开启。
-- 仅建表。运行系统请另用空库执行 Django 迁移并初始化演示数据。
SET NAMES utf8mb4;

CREATE TABLE `auth_group` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `django_content_type` (
  `id` int NOT NULL AUTO_INCREMENT,
  `app_label` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `model` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `django_content_type_app_label_model_76bd3d3b_uniq` (`app_label`,`model`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `django_migrations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `app` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `applied` datetime(6) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `django_session` (
  `session_key` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `session_data` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `expire_date` datetime(6) NOT NULL,
  PRIMARY KEY (`session_key`),
  KEY `django_session_expire_date_a5c62663` (`expire_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_user` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `password` varchar(128) COLLATE utf8mb4_unicode_ci NOT NULL,
  `last_login` datetime(6) DEFAULT NULL,
  `is_superuser` tinyint(1) NOT NULL,
  `username` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `first_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `last_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(254) COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_staff` tinyint(1) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `date_joined` datetime(6) NOT NULL,
  `role` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `display_name` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_station` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `code` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `location` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`),
  UNIQUE KEY `code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `auth_permission` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `content_type_id` int NOT NULL,
  `codename` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_permission_content_type_id_codename_01ab375a_uniq` (`content_type_id`,`codename`),
  CONSTRAINT `auth_permission_content_type_id_2f476e4b_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_user_groups` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `group_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ops_user_groups_user_id_group_id_92083828_uniq` (`user_id`,`group_id`),
  KEY `ops_user_groups_group_id_ec89a3ec_fk_auth_group_id` (`group_id`),
  CONSTRAINT `ops_user_groups_group_id_ec89a3ec_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`),
  CONSTRAINT `ops_user_groups_user_id_a4efa0a8_fk_ops_user_id` FOREIGN KEY (`user_id`) REFERENCES `ops_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `token_blacklist_outstandingtoken` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `token` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `expires_at` datetime(6) NOT NULL,
  `user_id` bigint DEFAULT NULL,
  `jti` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `token_blacklist_outstandingtoken_jti_hex_d9bdf6f7_uniq` (`jti`),
  KEY `token_blacklist_outstandingtoken_user_id_83bc629a_fk_ops_user_id` (`user_id`),
  CONSTRAINT `token_blacklist_outstandingtoken_user_id_83bc629a_fk_ops_user_id` FOREIGN KEY (`user_id`) REFERENCES `ops_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_audit` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `category` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `action` varchar(60) COLLATE utf8mb4_unicode_ci NOT NULL,
  `object_type` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `object_id` int unsigned DEFAULT NULL,
  `detail` json NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `actor_id` bigint DEFAULT NULL,
  `station_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_audit_actor_id_6e02e037_fk_ops_user_id` (`actor_id`),
  KEY `ops_audit_station_id_dbb92e7d_fk_ops_station_id` (`station_id`),
  CONSTRAINT `ops_audit_actor_id_6e02e037_fk_ops_user_id` FOREIGN KEY (`actor_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_audit_station_id_dbb92e7d_fk_ops_station_id` FOREIGN KEY (`station_id`) REFERENCES `ops_station` (`id`),
  CONSTRAINT `ops_audit_chk_1` CHECK ((`object_id` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_device` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `model_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `commissioned_on` date DEFAULT NULL,
  `responsible` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `station_id` bigint NOT NULL,
  `installation_location` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `code` (`code`),
  KEY `ops_device_station_id_0d3e7426_fk_ops_station_id` (`station_id`),
  CONSTRAINT `ops_device_station_id_0d3e7426_fk_ops_station_id` FOREIGN KEY (`station_id`) REFERENCES `ops_station` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_modelversion` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `series_key` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `relative_path` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `checksum` varchar(64) COLLATE utf8mb4_unicode_ci NOT NULL,
  `training_cutoff` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `metrics` json NOT NULL,
  `parameters` json NOT NULL,
  `is_published` tinyint(1) NOT NULL,
  `published_at` datetime(6) DEFAULT NULL,
  `published_by_id` bigint DEFAULT NULL,
  `station_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`),
  KEY `ops_modelversion_published_by_id_b14152a0_fk_ops_user_id` (`published_by_id`),
  KEY `ops_modelversion_station_id_59a505a7_fk_ops_station_id` (`station_id`),
  CONSTRAINT `ops_modelversion_published_by_id_b14152a0_fk_ops_user_id` FOREIGN KEY (`published_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_modelversion_station_id_59a505a7_fk_ops_station_id` FOREIGN KEY (`station_id`) REFERENCES `ops_station` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_user_stations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `station_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ops_user_stations_user_id_station_id_6744e649_uniq` (`user_id`,`station_id`),
  KEY `ops_user_stations_station_id_51bee1d2_fk_ops_station_id` (`station_id`),
  CONSTRAINT `ops_user_stations_station_id_51bee1d2_fk_ops_station_id` FOREIGN KEY (`station_id`) REFERENCES `ops_station` (`id`),
  CONSTRAINT `ops_user_stations_user_id_f3fc641b_fk_ops_user_id` FOREIGN KEY (`user_id`) REFERENCES `ops_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `auth_group_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `group_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_group_permissions_group_id_permission_id_0cd325b0_uniq` (`group_id`,`permission_id`),
  KEY `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` (`permission_id`),
  CONSTRAINT `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `auth_group_permissions_group_id_b120cbf9_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_user_user_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ops_user_user_permissions_user_id_permission_id_ec6aa09f_uniq` (`user_id`,`permission_id`),
  KEY `ops_user_user_permis_permission_id_03852b2e_fk_auth_perm` (`permission_id`),
  CONSTRAINT `ops_user_user_permis_permission_id_03852b2e_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `ops_user_user_permissions_user_id_174a6374_fk_ops_user_id` FOREIGN KEY (`user_id`) REFERENCES `ops_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `token_blacklist_blacklistedtoken` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `blacklisted_at` datetime(6) NOT NULL,
  `token_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `token_id` (`token_id`),
  CONSTRAINT `token_blacklist_blacklistedtoken_token_id_3cc7fe56_fk` FOREIGN KEY (`token_id`) REFERENCES `token_blacklist_outstandingtoken` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_datasource` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(60) COLLATE utf8mb4_unicode_ci NOT NULL,
  `series_key` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `provenance` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `checksum` varchar(64) COLLATE utf8mb4_unicode_ci NOT NULL,
  `scale` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `timezone_note` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `cursor` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `replay_batch` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `revision` int unsigned NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `device_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `device_id` (`device_id`),
  CONSTRAINT `ops_datasource_device_id_8b5a81c3_fk_ops_device_id` FOREIGN KEY (`device_id`) REFERENCES `ops_device` (`id`),
  CONSTRAINT `ops_datasource_chk_1` CHECK ((`revision` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_inspectionplan` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `period_days` int unsigned NOT NULL,
  `next_due` date NOT NULL,
  `checklist` json NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `assignee_id` bigint NOT NULL,
  `created_by_id` bigint NOT NULL,
  `device_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_inspectionplan_assignee_id_1a94f3d7_fk_ops_user_id` (`assignee_id`),
  KEY `ops_inspectionplan_created_by_id_8656432b_fk_ops_user_id` (`created_by_id`),
  KEY `ops_inspectionplan_device_id_afd1a85d_fk_ops_device_id` (`device_id`),
  CONSTRAINT `ops_inspectionplan_assignee_id_1a94f3d7_fk_ops_user_id` FOREIGN KEY (`assignee_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_inspectionplan_created_by_id_8656432b_fk_ops_user_id` FOREIGN KEY (`created_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_inspectionplan_device_id_afd1a85d_fk_ops_device_id` FOREIGN KEY (`device_id`) REFERENCES `ops_device` (`id`),
  CONSTRAINT `ops_inspectionplan_chk_1` CHECK ((`period_days` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_alertrule` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `threshold` double NOT NULL,
  `version` int unsigned NOT NULL,
  `description` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `created_by_id` bigint NOT NULL,
  `source_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_source_rule` (`source_id`,`version`),
  KEY `ops_alertrule_created_by_id_4265ee7b_fk_ops_user_id` (`created_by_id`),
  CONSTRAINT `ops_alertrule_created_by_id_4265ee7b_fk_ops_user_id` FOREIGN KEY (`created_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_alertrule_source_id_0f58d521_fk_ops_datasource_id` FOREIGN KEY (`source_id`) REFERENCES `ops_datasource` (`id`),
  CONSTRAINT `ops_alertrule_chk_1` CHECK ((`version` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_importbatch` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `checksum` varchar(64) COLLATE utf8mb4_unicode_ci NOT NULL,
  `rows_added` int unsigned NOT NULL,
  `rows_duplicate` int unsigned NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `actor_id` bigint NOT NULL,
  `source_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_importbatch_actor_id_25b0d842_fk_ops_user_id` (`actor_id`),
  KEY `ops_importbatch_source_id_8bd79e4b_fk_ops_datasource_id` (`source_id`),
  CONSTRAINT `ops_importbatch_actor_id_25b0d842_fk_ops_user_id` FOREIGN KEY (`actor_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_importbatch_source_id_8bd79e4b_fk_ops_datasource_id` FOREIGN KEY (`source_id`) REFERENCES `ops_datasource` (`id`),
  CONSTRAINT `ops_importbatch_chk_1` CHECK ((`rows_added` >= 0)),
  CONSTRAINT `ops_importbatch_chk_2` CHECK ((`rows_duplicate` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_reading` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `source_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `OT` double NOT NULL,
  `HUFL` double NOT NULL,
  `HULL` double NOT NULL,
  `MUFL` double NOT NULL,
  `MULL` double NOT NULL,
  `LUFL` double NOT NULL,
  `LULL` double NOT NULL,
  `source_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_source_time` (`source_id`,`source_time`),
  CONSTRAINT `ops_reading_source_id_10482083_fk_ops_datasource_id` FOREIGN KEY (`source_id`) REFERENCES `ops_datasource` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_inspectiontask` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `due_date` date NOT NULL,
  `checklist` json NOT NULL,
  `status` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `notes` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  `completed_at` datetime(6) DEFAULT NULL,
  `assignee_id` bigint NOT NULL,
  `created_by_id` bigint NOT NULL,
  `device_id` bigint NOT NULL,
  `plan_id` bigint DEFAULT NULL,
  `cancelled_from_draft` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_plan_due` (`plan_id`,`due_date`),
  KEY `ops_inspectiontask_assignee_id_47cefcec_fk_ops_user_id` (`assignee_id`),
  KEY `ops_inspectiontask_created_by_id_573e3e1d_fk_ops_user_id` (`created_by_id`),
  KEY `ops_inspectiontask_device_id_163f1b1b_fk_ops_device_id` (`device_id`),
  CONSTRAINT `ops_inspectiontask_assignee_id_47cefcec_fk_ops_user_id` FOREIGN KEY (`assignee_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_inspectiontask_created_by_id_573e3e1d_fk_ops_user_id` FOREIGN KEY (`created_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_inspectiontask_device_id_163f1b1b_fk_ops_device_id` FOREIGN KEY (`device_id`) REFERENCES `ops_device` (`id`),
  CONSTRAINT `ops_inspectiontask_plan_id_de4cde7c_fk_ops_inspectionplan_id` FOREIGN KEY (`plan_id`) REFERENCES `ops_inspectionplan` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_prediction` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `replay_batch` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `source_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `target_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `value` double NOT NULL,
  `threshold` double NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `model_id` bigint NOT NULL,
  `rule_id` bigint NOT NULL,
  `source_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_prediction` (`source_id`,`model_id`,`rule_id`,`replay_batch`,`source_time`),
  KEY `ops_prediction_model_id_b5dc509e_fk_ops_modelversion_id` (`model_id`),
  KEY `ops_prediction_rule_id_cbe528af_fk_ops_alertrule_id` (`rule_id`),
  CONSTRAINT `ops_prediction_model_id_b5dc509e_fk_ops_modelversion_id` FOREIGN KEY (`model_id`) REFERENCES `ops_modelversion` (`id`),
  CONSTRAINT `ops_prediction_rule_id_cbe528af_fk_ops_alertrule_id` FOREIGN KEY (`rule_id`) REFERENCES `ops_alertrule` (`id`),
  CONSTRAINT `ops_prediction_source_id_5bb954de_fk_ops_datasource_id` FOREIGN KEY (`source_id`) REFERENCES `ops_datasource` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_tasksubmission` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `checks` json NOT NULL,
  `note` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `author_id` bigint NOT NULL,
  `task_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_tasksubmission_author_id_4fc730d0_fk_ops_user_id` (`author_id`),
  KEY `ops_tasksubmission_task_id_9f7a858e_fk_ops_inspectiontask_id` (`task_id`),
  CONSTRAINT `ops_tasksubmission_author_id_4fc730d0_fk_ops_user_id` FOREIGN KEY (`author_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_tasksubmission_task_id_9f7a858e_fk_ops_inspectiontask_id` FOREIGN KEY (`task_id`) REFERENCES `ops_inspectiontask` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_alert` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `kind` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `replay_batch` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `first_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `last_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `value` double NOT NULL,
  `peak_value` double NOT NULL,
  `threshold` double NOT NULL,
  `trigger_count` int unsigned NOT NULL,
  `resolution` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `note` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `closed_at` datetime(6) DEFAULT NULL,
  `confirmed_by_id` bigint DEFAULT NULL,
  `rule_id` bigint NOT NULL,
  `source_id` bigint NOT NULL,
  `prediction_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_alert_prediction_id_e9e400e2_fk_ops_prediction_id` (`prediction_id`),
  KEY `ops_alert_confirmed_by_id_610b4944_fk_ops_user_id` (`confirmed_by_id`),
  KEY `ops_alert_rule_id_aebc642d_fk_ops_alertrule_id` (`rule_id`),
  KEY `ops_alert_source_id_f36fab1a_fk_ops_datasource_id` (`source_id`),
  CONSTRAINT `ops_alert_confirmed_by_id_610b4944_fk_ops_user_id` FOREIGN KEY (`confirmed_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_alert_prediction_id_e9e400e2_fk_ops_prediction_id` FOREIGN KEY (`prediction_id`) REFERENCES `ops_prediction` (`id`),
  CONSTRAINT `ops_alert_rule_id_aebc642d_fk_ops_alertrule_id` FOREIGN KEY (`rule_id`) REFERENCES `ops_alertrule` (`id`),
  CONSTRAINT `ops_alert_source_id_f36fab1a_fk_ops_datasource_id` FOREIGN KEY (`source_id`) REFERENCES `ops_datasource` (`id`),
  CONSTRAINT `ops_alert_chk_1` CHECK ((`trigger_count` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_alertevidence` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `replay_batch` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `kind` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `source_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `target_time` varchar(19) COLLATE utf8mb4_unicode_ci NOT NULL,
  `value` double NOT NULL,
  `alert_id` bigint NOT NULL,
  `rule_id` bigint NOT NULL,
  `source_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_alert_evidence` (`source_id`,`rule_id`,`replay_batch`,`kind`,`source_time`),
  KEY `ops_alertevidence_alert_id_28a62222_fk_ops_alert_id` (`alert_id`),
  KEY `ops_alertevidence_rule_id_5dbf5597_fk_ops_alertrule_id` (`rule_id`),
  CONSTRAINT `ops_alertevidence_alert_id_28a62222_fk_ops_alert_id` FOREIGN KEY (`alert_id`) REFERENCES `ops_alert` (`id`),
  CONSTRAINT `ops_alertevidence_rule_id_5dbf5597_fk_ops_alertrule_id` FOREIGN KEY (`rule_id`) REFERENCES `ops_alertrule` (`id`),
  CONSTRAINT `ops_alertevidence_source_id_2cbdd60b_fk_ops_datasource_id` FOREIGN KEY (`source_id`) REFERENCES `ops_datasource` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_workorder` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `due_date` date NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  `closed_at` datetime(6) DEFAULT NULL,
  `alert_id` bigint DEFAULT NULL,
  `assignee_id` bigint NOT NULL,
  `created_by_id` bigint NOT NULL,
  `device_id` bigint NOT NULL,
  `reviewer_id` bigint DEFAULT NULL,
  `submitted_by_id` bigint DEFAULT NULL,
  `task_id` bigint DEFAULT NULL,
  `dispatch_key` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `alert_id` (`alert_id`),
  UNIQUE KEY `dispatch_key` (`dispatch_key`),
  KEY `ops_workorder_assignee_id_a2fda1be_fk_ops_user_id` (`assignee_id`),
  KEY `ops_workorder_created_by_id_67f4d35c_fk_ops_user_id` (`created_by_id`),
  KEY `ops_workorder_device_id_b133ab76_fk_ops_device_id` (`device_id`),
  KEY `ops_workorder_reviewer_id_01df4873_fk_ops_user_id` (`reviewer_id`),
  KEY `ops_workorder_submitted_by_id_4f20a326_fk_ops_user_id` (`submitted_by_id`),
  KEY `ops_workorder_task_id_d2330b1e_fk_ops_inspectiontask_id` (`task_id`),
  CONSTRAINT `ops_workorder_alert_id_e09bfe67_fk_ops_alert_id` FOREIGN KEY (`alert_id`) REFERENCES `ops_alert` (`id`),
  CONSTRAINT `ops_workorder_assignee_id_a2fda1be_fk_ops_user_id` FOREIGN KEY (`assignee_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_workorder_created_by_id_67f4d35c_fk_ops_user_id` FOREIGN KEY (`created_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_workorder_device_id_b133ab76_fk_ops_device_id` FOREIGN KEY (`device_id`) REFERENCES `ops_device` (`id`),
  CONSTRAINT `ops_workorder_reviewer_id_01df4873_fk_ops_user_id` FOREIGN KEY (`reviewer_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_workorder_submitted_by_id_4f20a326_fk_ops_user_id` FOREIGN KEY (`submitted_by_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_workorder_task_id_d2330b1e_fk_ops_inspectiontask_id` FOREIGN KEY (`task_id`) REFERENCES `ops_inspectiontask` (`id`),
  CONSTRAINT `order_requires_source` CHECK (((`alert_id` is not null) or (`task_id` is not null)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_attachment` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `original_name` varchar(120) COLLATE utf8mb4_unicode_ci NOT NULL,
  `file` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `content_type` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `size` int unsigned NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `author_id` bigint NOT NULL,
  `task_id` bigint DEFAULT NULL,
  `order_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_attachment_author_id_b3fcec2d_fk_ops_user_id` (`author_id`),
  KEY `ops_attachment_task_id_dec180ac_fk_ops_inspectiontask_id` (`task_id`),
  KEY `ops_attachment_order_id_0ed15487_fk_ops_workorder_id` (`order_id`),
  CONSTRAINT `ops_attachment_author_id_b3fcec2d_fk_ops_user_id` FOREIGN KEY (`author_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_attachment_order_id_0ed15487_fk_ops_workorder_id` FOREIGN KEY (`order_id`) REFERENCES `ops_workorder` (`id`),
  CONSTRAINT `ops_attachment_task_id_dec180ac_fk_ops_inspectiontask_id` FOREIGN KEY (`task_id`) REFERENCES `ops_inspectiontask` (`id`),
  CONSTRAINT `attachment_one_owner` CHECK ((((`task_id` is not null) and (`order_id` is null)) or ((`task_id` is null) and (`order_id` is not null)))),
  CONSTRAINT `ops_attachment_chk_1` CHECK ((`size` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `ops_worklog` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `action` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `note` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `author_id` bigint NOT NULL,
  `order_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ops_worklog_author_id_2225c8b5_fk_ops_user_id` (`author_id`),
  KEY `ops_worklog_order_id_98735431_fk_ops_workorder_id` (`order_id`),
  CONSTRAINT `ops_worklog_author_id_2225c8b5_fk_ops_user_id` FOREIGN KEY (`author_id`) REFERENCES `ops_user` (`id`),
  CONSTRAINT `ops_worklog_order_id_98735431_fk_ops_workorder_id` FOREIGN KEY (`order_id`) REFERENCES `ops_workorder` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
