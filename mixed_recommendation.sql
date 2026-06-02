/*
 Navicat Premium Data Transfer

 Source Server         : lv-you
 Source Server Type    : MySQL
 Source Server Version : 50728
 Source Host           : localhost:3306
 Source Schema         : mixed_recommendation

 Target Server Type    : MySQL
 Target Server Version : 50728
 File Encoding         : 65001

 Date: 28/03/2025 22:20:37
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for py_user
-- ----------------------------
DROP TABLE IF EXISTS `py_user`;
CREATE TABLE `py_user`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '用户名',
  `password` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '密码',
  `nickname` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '真实姓名',
  `sex` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '性别',
  `age` int(11) NULL DEFAULT NULL COMMENT '年龄',
  `phone` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '电话',
  `email` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '邮箱',
  `birthday` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '生日',
  `card` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '身份证',
  `content` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `remarks` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '备注',
  `role` varchar(255) CHARACTER SET latin1 COLLATE latin1_swedish_ci NULL DEFAULT NULL COMMENT '角色',
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 7 CHARACTER SET = latin1 COLLATE = latin1_swedish_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of py_user
-- ----------------------------
INSERT INTO `py_user` VALUES (1, 'user', '123456', '23', '男', 23, '15618776652', '23@qq.com', '23', '23', '23', NULL, 'user');
INSERT INTO `py_user` VALUES (2, 'admin', '123456', '管理员', '男', 32, '18807391020', '23@qq.com', '23', '23', '23', NULL, 'admin');
INSERT INTO `py_user` VALUES (3, 'Jerr', '123456', 'Jerr', '女', 25, '188156161', '2222', '2025-01-27', '212', '12', '121', 'user');
INSERT INTO `py_user` VALUES (4, 'a5231226', '123', '张三', '男', 22, '11', '33', '2025-01-22', '22', '11', '22', 'user');
INSERT INTO `py_user` VALUES (5, 'admin123', '123', 'ddd', '男', 112, '12', '12', '2025-01-27', '12', '12', '12', 'admin');
INSERT INTO `py_user` VALUES (6, '777', '777', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'user');

SET FOREIGN_KEY_CHECKS = 1;
