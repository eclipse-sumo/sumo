-- Hand-written synthetic dump, made-up numbers (row-per-line layout)
DROP TABLE IF EXISTS `fueltype`;
CREATE TABLE `fueltype` (
  `fuelTypeID` smallint(6) NOT NULL DEFAULT 0,
  `defaultFormulationID` smallint(6) NOT NULL DEFAULT 0,
  `fuelTypeDesc` char(50) DEFAULT NULL,
  `fuelSulfurBase` float DEFAULT NULL,
  PRIMARY KEY (`fuelTypeID`)
) ENGINE=InnoDB DEFAULT CHARSET=latin1;
LOCK TABLES `fueltype` WRITE;
INSERT INTO `fueltype` VALUES (1,10,'Gasoline',30.5);
INSERT INTO `fueltype` VALUES (5,20,'Ethanol (E-85)',NULL);
INSERT INTO `fueltype` VALUES (9,99,'O\'Brien\\fuel',-1.5e-3);
UNLOCK TABLES;
CREATE TABLE `emissionrate` (
  `sourceBinID` bigint(20) NOT NULL DEFAULT 0,
  `polProcessID` int(11) NOT NULL DEFAULT 0,
  `opModeID` smallint(6) NOT NULL DEFAULT 0,
  `meanBaseRate` float DEFAULT NULL,
  PRIMARY KEY (`opModeID`,`polProcessID`,`sourceBinID`),
  KEY `sourceBinID` (`sourceBinID`)
) ENGINE=InnoDB DEFAULT CHARSET=latin1;
INSERT INTO `emissionrate` VALUES (1010100000000000001,9101,16,12.5);
INSERT INTO `emissionrate` VALUES (1010100000000000001,9101,15,NULL);
INSERT INTO `emissionrate` VALUES (2020200000000000002,9102,0,0.25);
-- Dump completed on 2026-01-01  0:00:00
