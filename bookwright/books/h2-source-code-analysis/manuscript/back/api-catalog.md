# 附录：公开 API 源码坐标总览

> 由源码清单确定生成，按包与单元列出全部公开 API 与源码坐标；行号对应当前源码树。

## org.h2

### `Driver` — `org/h2/Driver.java:31`

- `Driver.acceptsURL` — `org/h2/Driver.java:76`
- `Driver.connect` — `org/h2/Driver.java:55`
- `Driver.getMajorVersion` — `org/h2/Driver.java:95`
- `Driver.getMinorVersion` — `org/h2/Driver.java:106`
- `Driver.getParentLogger` — `org/h2/Driver.java:138`
- `Driver.getPropertyInfo` — `org/h2/Driver.java:119`
- `Driver.jdbcCompliant` — `org/h2/Driver.java:130`
- `Driver.load` — `org/h2/Driver.java:146`
- `Driver.setDefaultConnection` — `org/h2/Driver.java:178`
- `Driver.setThreadContextClassLoader` — `org/h2/Driver.java:190`
- `Driver.unload` — `org/h2/Driver.java:161`

## org.h2.api

### `Aggregate` — `org/h2/api/Aggregate.java:15`

- `Aggregate.add` — `org/h2/api/Aggregate.java:48`
- `Aggregate.getInternalType` — `org/h2/api/Aggregate.java:38`
- `Aggregate.getResult` — `org/h2/api/Aggregate.java:58`
- `Aggregate.init` — `org/h2/api/Aggregate.java:24`

### `AggregateFunction` — `org/h2/api/AggregateFunction.java:20`

- `AggregateFunction.add` — `org/h2/api/AggregateFunction.java:52`
- `AggregateFunction.getResult` — `org/h2/api/AggregateFunction.java:62`
- `AggregateFunction.getType` — `org/h2/api/AggregateFunction.java:42`
- `AggregateFunction.init` — `org/h2/api/AggregateFunction.java:29`

### `CredentialsValidator` — `org/h2/api/CredentialsValidator.java:18`

- `CredentialsValidator.validateCredentials` — `org/h2/api/CredentialsValidator.java:30`

### `DatabaseEventListener` — `org/h2/api/DatabaseEventListener.java:17`

- `DatabaseEventListener.closingDatabase` — `org/h2/api/DatabaseEventListener.java:109`
- `DatabaseEventListener.exceptionThrown` — `org/h2/api/DatabaseEventListener.java:85`
- `DatabaseEventListener.init` — `org/h2/api/DatabaseEventListener.java:69`
- `DatabaseEventListener.opened` — `org/h2/api/DatabaseEventListener.java:76`
- `DatabaseEventListener.setProgress` — `org/h2/api/DatabaseEventListener.java:101`

### `ErrorCode` — `org/h2/api/ErrorCode.java:27`

- `ErrorCode.getState` — `org/h2/api/ErrorCode.java:2317`
- `ErrorCode.isCommon` — `org/h2/api/ErrorCode.java:2287`

### `H2Type` — `org/h2/api/H2Type.java:17`

- `H2Type.array` — `org/h2/api/H2Type.java:258`
- `H2Type.getName` — `org/h2/api/H2Type.java:296`
- `H2Type.getVendor` — `org/h2/api/H2Type.java:301`
- `H2Type.getVendorTypeNumber` — `org/h2/api/H2Type.java:312`
- `H2Type.row` — `org/h2/api/H2Type.java:270`
- `H2Type.toString` — `org/h2/api/H2Type.java:317`

### `Interval` — `org/h2/api/Interval.java:17`

- `Interval.equals` — `org/h2/api/Interval.java:617`
- `Interval.getDays` — `org/h2/api/Interval.java:543`
- `Interval.getHours` — `org/h2/api/Interval.java:552`
- `Interval.getLeading` — `org/h2/api/Interval.java:506`
- `Interval.getMinutes` — `org/h2/api/Interval.java:561`
- `Interval.getMonths` — `org/h2/api/Interval.java:534`
- `Interval.getNanosOfSecond` — `org/h2/api/Interval.java:582`
- `Interval.getQualifier` — `org/h2/api/Interval.java:487`
- `Interval.getRemaining` — `org/h2/api/Interval.java:516`
- `Interval.getSeconds` — `org/h2/api/Interval.java:570`
- `Interval.getSecondsAndNanos` — `org/h2/api/Interval.java:601`
- `Interval.getYears` — `org/h2/api/Interval.java:525`
- `Interval.hashCode` — `org/h2/api/Interval.java:606`
- `Interval.isNegative` — `org/h2/api/Interval.java:496`
- `Interval.ofDays` — `org/h2/api/Interval.java:69`
- `Interval.ofDaysHours` — `org/h2/api/Interval.java:198`
- `Interval.ofDaysHoursMinutes` — `org/h2/api/Interval.java:230`
- `Interval.ofDaysHoursMinutesNanos` — `org/h2/api/Interval.java:294`
- `Interval.ofDaysHoursMinutesSeconds` — `org/h2/api/Interval.java:273`
- `Interval.ofHours` — `org/h2/api/Interval.java:80`
- `Interval.ofHoursMinutes` — `org/h2/api/Interval.java:335`
- `Interval.ofHoursMinutesNanos` — `org/h2/api/Interval.java:386`
- `Interval.ofHoursMinutesSeconds` — `org/h2/api/Interval.java:367`
- `Interval.ofMinutes` — `org/h2/api/Interval.java:91`

### `IntervalQualifier` — `org/h2/api/IntervalQualifier.java:11`

- `IntervalQualifier.getTypeName` — `org/h2/api/IntervalQualifier.java:253`
- `IntervalQualifier.hasDays` — `org/h2/api/IntervalQualifier.java:165`
- `IntervalQualifier.hasHours` — `org/h2/api/IntervalQualifier.java:182`
- `IntervalQualifier.hasMinutes` — `org/h2/api/IntervalQualifier.java:201`
- `IntervalQualifier.hasMonths` — `org/h2/api/IntervalQualifier.java:156`
- `IntervalQualifier.hasMultipleFields` — `org/h2/api/IntervalQualifier.java:237`
- `IntervalQualifier.hasSeconds` — `org/h2/api/IntervalQualifier.java:220`
- `IntervalQualifier.hasYears` — `org/h2/api/IntervalQualifier.java:147`
- `IntervalQualifier.isDayTime` — `org/h2/api/IntervalQualifier.java:138`
- `IntervalQualifier.isYearMonth` — `org/h2/api/IntervalQualifier.java:129`
- `IntervalQualifier.toString` — `org/h2/api/IntervalQualifier.java:242`
- `IntervalQualifier.valueOf` — `org/h2/api/IntervalQualifier.java:87`

### `JavaObjectSerializer` — `org/h2/api/JavaObjectSerializer.java:14`

- `JavaObjectSerializer.deserialize` — `org/h2/api/JavaObjectSerializer.java:32`
- `JavaObjectSerializer.serialize` — `org/h2/api/JavaObjectSerializer.java:23`

### `TableEngine` — `org/h2/api/TableEngine.java:17`

- `TableEngine.createTable` — `org/h2/api/TableEngine.java:25`

### `Trigger` — `org/h2/api/Trigger.java:14`

- `Trigger.close` — `org/h2/api/Trigger.java:91`
- `Trigger.fire` — `org/h2/api/Trigger.java:81`
- `Trigger.init` — `org/h2/api/Trigger.java:54`
- `Trigger.remove` — `org/h2/api/Trigger.java:100`

### `UserToRolesMapper` — `org/h2/api/UserToRolesMapper.java:21`

- `UserToRolesMapper.mapUserToRoles` — `org/h2/api/UserToRolesMapper.java:32`

## org.h2.bnf

### `Bnf` — `org/h2/bnf/Bnf.java:28`

- `Bnf.addAlias` — `org/h2/bnf/Bnf.java:68`
- `Bnf.getInstance` — `org/h2/bnf/Bnf.java:52`
- `Bnf.getNextTokenList` — `org/h2/bnf/Bnf.java:357`
- `Bnf.getRuleHead` — `org/h2/bnf/Bnf.java:196`
- `Bnf.getRuleMapKey` — `org/h2/bnf/Bnf.java:177`
- `Bnf.getStatements` — `org/h2/bnf/Bnf.java:410`
- `Bnf.getTokenizer` — `org/h2/bnf/Bnf.java:420`
- `Bnf.linkStatements` — `org/h2/bnf/Bnf.java:380`
- `Bnf.startWithSpace` — `org/h2/bnf/Bnf.java:167`
- `Bnf.toString` — `org/h2/bnf/Bnf.java:298`
- `Bnf.updateTopic` — `org/h2/bnf/Bnf.java:393`
- `Bnf.visit` — `org/h2/bnf/Bnf.java:152`

### `BnfVisitor` — `org/h2/bnf/BnfVisitor.java:13`

- `BnfVisitor.visitRuleElement` — `org/h2/bnf/BnfVisitor.java:22`
- `BnfVisitor.visitRuleExtension` — `org/h2/bnf/BnfVisitor.java:67`
- `BnfVisitor.visitRuleFixed` — `org/h2/bnf/BnfVisitor.java:37`
- `BnfVisitor.visitRuleList` — `org/h2/bnf/BnfVisitor.java:45`
- `BnfVisitor.visitRuleOptional` — `org/h2/bnf/BnfVisitor.java:52`
- `BnfVisitor.visitRuleRepeat` — `org/h2/bnf/BnfVisitor.java:30`

### `Rule` — `org/h2/bnf/Rule.java:13`

- `Rule.accept` — `org/h2/bnf/Rule.java:36`
- `Rule.autoComplete` — `org/h2/bnf/Rule.java:29`
- `Rule.setLinks` — `org/h2/bnf/Rule.java:20`

### `RuleElement` — `org/h2/bnf/RuleElement.java:15`

- `RuleElement.accept` — `org/h2/bnf/RuleElement.java:32`
- `RuleElement.autoComplete` — `org/h2/bnf/RuleElement.java:57`
- `RuleElement.setLinks` — `org/h2/bnf/RuleElement.java:37`
- `RuleElement.toString` — `org/h2/bnf/RuleElement.java:101`

### `RuleExtension` — `org/h2/bnf/RuleExtension.java:13`

- `RuleExtension.accept` — `org/h2/bnf/RuleExtension.java:26`
- `RuleExtension.autoComplete` — `org/h2/bnf/RuleExtension.java:38`
- `RuleExtension.setLinks` — `org/h2/bnf/RuleExtension.java:31`
- `RuleExtension.toString` — `org/h2/bnf/RuleExtension.java:45`

### `RuleFixed` — `org/h2/bnf/RuleFixed.java:13`

- `RuleFixed.accept` — `org/h2/bnf/RuleFixed.java:42`
- `RuleFixed.autoComplete` — `org/h2/bnf/RuleFixed.java:52`
- `RuleFixed.setLinks` — `org/h2/bnf/RuleFixed.java:47`
- `RuleFixed.toString` — `org/h2/bnf/RuleFixed.java:240`

### `RuleHead` — `org/h2/bnf/RuleHead.java:11`

- `RuleHead.getRule` — `org/h2/bnf/RuleHead.java:26`
- `RuleHead.getSection` — `org/h2/bnf/RuleHead.java:34`
- `RuleHead.getTopic` — `org/h2/bnf/RuleHead.java:22`

### `RuleList` — `org/h2/bnf/RuleList.java:16`

- `RuleList.accept` — `org/h2/bnf/RuleList.java:38`
- `RuleList.autoComplete` — `org/h2/bnf/RuleList.java:53`
- `RuleList.setLinks` — `org/h2/bnf/RuleList.java:43`
- `RuleList.toString` — `org/h2/bnf/RuleList.java:75`

### `RuleOptional` — `org/h2/bnf/RuleOptional.java:13`

- `RuleOptional.accept` — `org/h2/bnf/RuleOptional.java:22`
- `RuleOptional.autoComplete` — `org/h2/bnf/RuleOptional.java:41`
- `RuleOptional.setLinks` — `org/h2/bnf/RuleOptional.java:34`
- `RuleOptional.toString` — `org/h2/bnf/RuleOptional.java:48`

### `RuleRepeat` — `org/h2/bnf/RuleRepeat.java:13`

- `RuleRepeat.accept` — `org/h2/bnf/RuleRepeat.java:24`
- `RuleRepeat.autoComplete` — `org/h2/bnf/RuleRepeat.java:34`
- `RuleRepeat.setLinks` — `org/h2/bnf/RuleRepeat.java:29`
- `RuleRepeat.toString` — `org/h2/bnf/RuleRepeat.java:57`

### `Sentence` — `org/h2/bnf/Sentence.java:20`

- `Sentence.add` — `org/h2/bnf/Sentence.java:144`
- `Sentence.addAlias` — `org/h2/bnf/Sentence.java:154`
- `Sentence.addQueryName` — `org/h2/bnf/Sentence.java:188`
- `Sentence.addTable` — `org/h2/bnf/Sentence.java:166`
- `Sentence.enterRule` — `org/h2/bnf/Sentence.java:106`
- `Sentence.exitRule` — `org/h2/bnf/Sentence.java:129`
- `Sentence.getAliases` — `org/h2/bnf/Sentence.java:209`
- `Sentence.getLastMatchedSchema` — `org/h2/bnf/Sentence.java:227`
- `Sentence.getLastMatchedTable` — `org/h2/bnf/Sentence.java:255`
- `Sentence.getLastTable` — `org/h2/bnf/Sentence.java:218`
- `Sentence.getNext` — `org/h2/bnf/Sentence.java:294`
- `Sentence.getQuery` — `org/h2/bnf/Sentence.java:276`
- `Sentence.getQueryNames` — `org/h2/bnf/Sentence.java:200`
- `Sentence.getQueryUpper` — `org/h2/bnf/Sentence.java:285`
- `Sentence.getTables` — `org/h2/bnf/Sentence.java:179`
- `Sentence.setLastMatchedSchema` — `org/h2/bnf/Sentence.java:237`
- `Sentence.setLastMatchedTable` — `org/h2/bnf/Sentence.java:246`
- `Sentence.setQuery` — `org/h2/bnf/Sentence.java:264`
- `Sentence.start` — `org/h2/bnf/Sentence.java:68`
- `Sentence.stopIfRequired` — `org/h2/bnf/Sentence.java:82`

## org.h2.bnf.context

### `DbColumn` — `org/h2/bnf/context/DbColumn.java:16`

- `DbColumn.getColumn` — `org/h2/bnf/context/DbColumn.java:82`
- `DbColumn.getDataType` — `org/h2/bnf/context/DbColumn.java:91`
- `DbColumn.getName` — `org/h2/bnf/context/DbColumn.java:98`
- `DbColumn.getPosition` — `org/h2/bnf/context/DbColumn.java:112`
- `DbColumn.getProcedureColumn` — `org/h2/bnf/context/DbColumn.java:69`
- `DbColumn.getQuotedName` — `org/h2/bnf/context/DbColumn.java:105`

### `DbContents` — `org/h2/bnf/context/DbContents.java:24`

- `DbContents.getDefaultSchema` — `org/h2/bnf/context/DbContents.java:45`
- `DbContents.getSchemas` — `org/h2/bnf/context/DbContents.java:115`
- `DbContents.isDB2` — `org/h2/bnf/context/DbContents.java:108`
- `DbContents.isDerby` — `org/h2/bnf/context/DbContents.java:52`
- `DbContents.isFirebird` — `org/h2/bnf/context/DbContents.java:59`
- `DbContents.isH2` — `org/h2/bnf/context/DbContents.java:66`
- `DbContents.isMSSQLServer` — `org/h2/bnf/context/DbContents.java:73`
- `DbContents.isMySQL` — `org/h2/bnf/context/DbContents.java:80`
- `DbContents.isOracle` — `org/h2/bnf/context/DbContents.java:87`
- `DbContents.isPostgreSQL` — `org/h2/bnf/context/DbContents.java:94`
- `DbContents.isSQLite` — `org/h2/bnf/context/DbContents.java:101`
- `DbContents.mayHaveStandardViews` — `org/h2/bnf/context/DbContents.java:124`
- `DbContents.quoteIdentifier` — `org/h2/bnf/context/DbContents.java:282`
- `DbContents.readContents` — `org/h2/bnf/context/DbContents.java:144`
- `DbContents.setMayHaveStandardViews` — `org/h2/bnf/context/DbContents.java:133`

### `DbContextRule` — `org/h2/bnf/context/DbContextRule.java:26`

- `DbContextRule.accept` — `org/h2/bnf/context/DbContextRule.java:67`
- `DbContextRule.autoComplete` — `org/h2/bnf/context/DbContextRule.java:72`
- `DbContextRule.setColumnType` — `org/h2/bnf/context/DbContextRule.java:57`
- `DbContextRule.setLinks` — `org/h2/bnf/context/DbContextRule.java:62`

### `DbProcedure` — `org/h2/bnf/context/DbProcedure.java:19`

- `DbProcedure.getName` — `org/h2/bnf/context/DbProcedure.java:52`
- `DbProcedure.getParameters` — `org/h2/bnf/context/DbProcedure.java:45`
- `DbProcedure.getQuotedName` — `org/h2/bnf/context/DbProcedure.java:59`
- `DbProcedure.getSchema` — `org/h2/bnf/context/DbProcedure.java:38`
- `DbProcedure.isReturnsResult` — `org/h2/bnf/context/DbProcedure.java:66`

### `DbSchema` — `org/h2/bnf/context/DbSchema.java:24`

- `DbSchema.getContents` — `org/h2/bnf/context/DbSchema.java:94`
- `DbSchema.getProcedures` — `org/h2/bnf/context/DbSchema.java:108`
- `DbSchema.getTables` — `org/h2/bnf/context/DbSchema.java:101`
- `DbSchema.readProcedures` — `org/h2/bnf/context/DbSchema.java:163`
- `DbSchema.readTables` — `org/h2/bnf/context/DbSchema.java:119`

### `DbTableOrView` — `org/h2/bnf/context/DbTableOrView.java:18`

- `DbTableOrView.getColumns` — `org/h2/bnf/context/DbTableOrView.java:63`
- `DbTableOrView.getName` — `org/h2/bnf/context/DbTableOrView.java:70`
- `DbTableOrView.getQuotedName` — `org/h2/bnf/context/DbTableOrView.java:84`
- `DbTableOrView.getSchema` — `org/h2/bnf/context/DbTableOrView.java:56`
- `DbTableOrView.isView` — `org/h2/bnf/context/DbTableOrView.java:77`
- `DbTableOrView.readColumns` — `org/h2/bnf/context/DbTableOrView.java:96`

## org.h2.command

### `Command` — `org/h2/command/Command.java:35`

- `Command.canReuse` — `org/h2/command/Command.java:407`
- `Command.cancel` — `org/h2/command/Command.java:389`
- `Command.close` — `org/h2/command/Command.java:384`
- `Command.executeBatchUpdate` — `org/h2/command/Command.java:258`
- `Command.executeQuery` — `org/h2/command/Command.java:185`
- `Command.executeUpdate` — `org/h2/command/Command.java:247`
- `Command.getDependencies` — `org/h2/command/Command.java:427`
- `Command.getMetaData` — `org/h2/command/Command.java:130`
- `Command.getParameters` — `org/h2/command/Command.java:89`
- `Command.invalidateCachedResult` — `org/h2/command/Command.java:433`
- `Command.isCacheable` — `org/h2/command/Command.java:398`
- `Command.isQuery` — `org/h2/command/Command.java:81`
- `Command.isReadOnly` — `org/h2/command/Command.java:96`
- `Command.isTransactional` — `org/h2/command/Command.java:73`
- `Command.query` — `org/h2/command/Command.java:127`
- `Command.queryMeta` — `org/h2/command/Command.java:103`
- `Command.reuse` — `org/h2/command/Command.java:415`
- `Command.stop` — `org/h2/command/Command.java:160`
- `Command.toString` — `org/h2/command/Command.java:394`
- `Command.update` — `org/h2/command/Command.java:118`

### `CommandContainer` — `org/h2/command/CommandContainer.java:40`

- `CommandContainer.addRow` — `org/h2/command/CommandContainer.java:67`
- `CommandContainer.getCommandType` — `org/h2/command/CommandContainer.java:248`
- `CommandContainer.getDependencies` — `org/h2/command/CommandContainer.java:253`
- `CommandContainer.getParameters` — `org/h2/command/CommandContainer.java:89`
- `CommandContainer.getRowCount` — `org/h2/command/CommandContainer.java:61`
- `CommandContainer.invalidateCachedResult` — `org/h2/command/CommandContainer.java:259`
- `CommandContainer.isCacheable` — `org/h2/command/CommandContainer.java:243`
- `CommandContainer.isQuery` — `org/h2/command/CommandContainer.java:103`
- `CommandContainer.isReadOnly` — `org/h2/command/CommandContainer.java:229`
- `CommandContainer.isTransactional` — `org/h2/command/CommandContainer.java:98`
- `CommandContainer.limitsWereApplied` — `org/h2/command/CommandContainer.java:56`
- `CommandContainer.query` — `org/h2/command/CommandContainer.java:216`
- `CommandContainer.queryMeta` — `org/h2/command/CommandContainer.java:238`
- `CommandContainer.update` — `org/h2/command/CommandContainer.java:124`

### `CommandInterface` — `org/h2/command/CommandInterface.java:18`

- `CommandInterface.cancel` — `org/h2/command/CommandInterface.java:644`
- `CommandInterface.close` — `org/h2/command/CommandInterface.java:639`
- `CommandInterface.executeBatchUpdate` — `org/h2/command/CommandInterface.java:625`
- `CommandInterface.executeQuery` — `org/h2/command/CommandInterface.java:595`
- `CommandInterface.executeUpdate` — `org/h2/command/CommandInterface.java:609`
- `CommandInterface.getCommandType` — `org/h2/command/CommandInterface.java:571`
- `CommandInterface.getMetaData` — `org/h2/command/CommandInterface.java:651`
- `CommandInterface.getParameters` — `org/h2/command/CommandInterface.java:585`
- `CommandInterface.isQuery` — `org/h2/command/CommandInterface.java:578`
- `CommandInterface.stop` — `org/h2/command/CommandInterface.java:633`

### `CommandRemote` — `org/h2/command/CommandRemote.java:36`

- `CommandRemote.cancel` — `org/h2/command/CommandRemote.java:427`
- `CommandRemote.close` — `org/h2/command/CommandRemote.java:391`
- `CommandRemote.executeBatchUpdate` — `org/h2/command/CommandRemote.java:251`
- `CommandRemote.executeQuery` — `org/h2/command/CommandRemote.java:159`
- `CommandRemote.executeUpdate` — `org/h2/command/CommandRemote.java:204`
- `CommandRemote.getCommandType` — `org/h2/command/CommandRemote.java:437`
- `CommandRemote.getMetaData` — `org/h2/command/CommandRemote.java:126`
- `CommandRemote.getParameters` — `org/h2/command/CommandRemote.java:109`
- `CommandRemote.isQuery` — `org/h2/command/CommandRemote.java:104`
- `CommandRemote.stop` — `org/h2/command/CommandRemote.java:63`
- `CommandRemote.toString` — `org/h2/command/CommandRemote.java:432`

### `Parser` — `org/h2/command/Parser.java:427`

- `Parser.newPrimaryKeyConstraintCommand` — `org/h2/command/Parser.java:9181`
- `Parser.parseDomainConstraintExpression` — `org/h2/command/Parser.java:9449`
- `Parser.parseExpression` — `org/h2/command/Parser.java:9437`
- `Parser.parseTableName` — `org/h2/command/Parser.java:9466`
- `Parser.prepare` — `org/h2/command/Parser.java:463`
- `Parser.prepareCommand` — `org/h2/command/Parser.java:494`
- `Parser.prepareQueryExpression` — `org/h2/command/Parser.java:479`
- `Parser.setQueryScope` — `org/h2/command/Parser.java:9427`
- `Parser.setRightsChecked` — `org/h2/command/Parser.java:9418`

### `ParserBase` — `org/h2/command/ParserBase.java:44`

- `ParserBase.formatNonKeywords` — `org/h2/command/ParserBase.java:93`
- `ParserBase.getLastParseIndex` — `org/h2/command/ParserBase.java:746`
- `ParserBase.parseColumnList` — `org/h2/command/ParserBase.java:247`
- `ParserBase.parseNonKeywords` — `org/h2/command/ParserBase.java:72`
- `ParserBase.quoteIdentifier` — `org/h2/command/ParserBase.java:55`
- `ParserBase.setLiteralsChecked` — `org/h2/command/ParserBase.java:215`
- `ParserBase.setSuppliedParameters` — `org/h2/command/ParserBase.java:219`
- `ParserBase.toString` — `org/h2/command/ParserBase.java:769`

### `Prepared` — `org/h2/command/Prepared.java:28`

- `Prepared.checkCanceled` — `org/h2/command/Prepared.java:340`
- `Prepared.collectDependencies` — `org/h2/command/Prepared.java:486`
- `Prepared.getCurrentRowNumber` — `org/h2/command/Prepared.java:418`
- `Prepared.getParameters` — `org/h2/command/Prepared.java:167`
- `Prepared.getPersistedObjectId` — `org/h2/command/Prepared.java:291`
- `Prepared.getPlanSQL` — `org/h2/command/Prepared.java:320`
- `Prepared.getSQL` — `org/h2/command/Prepared.java:271`
- `Prepared.getSQLTokens` — `org/h2/command/Prepared.java:280`
- `Prepared.getSession` — `org/h2/command/Prepared.java:477`
- `Prepared.getSimpleSQL` — `org/h2/command/Prepared.java:448`
- `Prepared.getType` — `org/h2/command/Prepared.java:106`
- `Prepared.invalidateCachedResult` — `org/h2/command/Prepared.java:501`
- `Prepared.isCacheable` — `org/h2/command/Prepared.java:473`
- `Prepared.isQuery` — `org/h2/command/Prepared.java:222`
- `Prepared.isReadOnly` — `org/h2/command/Prepared.java:113`
- `Prepared.isRetryable` — `org/h2/command/Prepared.java:497`
- `Prepared.isTransactional` — `org/h2/command/Prepared.java:91`
- `Prepared.isWithParamValues` — `org/h2/command/Prepared.java:176`
- `Prepared.needRecompile` — `org/h2/command/Prepared.java:122`
- `Prepared.prepare` — `org/h2/command/Prepared.java:229`
- `Prepared.query` — `org/h2/command/Prepared.java:251`
- `Prepared.queryMeta` — `org/h2/command/Prepared.java:98`
- `Prepared.setCommand` — `org/h2/command/Prepared.java:213`
- `Prepared.setCurrentRowNumber` — `org/h2/command/Prepared.java:405`

### `QueryScope` — `org/h2/command/QueryScope.java:15`


### `Token` — `org/h2/command/Token.java:23`

- `Token.toString` — `org/h2/command/Token.java:476`

### `Tokenizer` — `org/h2/command/Tokenizer.java:145`


## org.h2.command.ddl

### `AlterDomain` — `org/h2/command/ddl/AlterDomain.java:22`

- `AlterDomain.forAllDependencies` — `org/h2/command/ddl/AlterDomain.java:38`
- `AlterDomain.setDomainName` — `org/h2/command/ddl/AlterDomain.java:89`
- `AlterDomain.setIfDomainExists` — `org/h2/command/ddl/AlterDomain.java:93`

### `AlterDomainAddConstraint` — `org/h2/command/ddl/AlterDomainAddConstraint.java:21`

- `AlterDomainAddConstraint.getConstraintName` — `org/h2/command/ddl/AlterDomainAddConstraint.java:84`
- `AlterDomainAddConstraint.getType` — `org/h2/command/ddl/AlterDomainAddConstraint.java:89`
- `AlterDomainAddConstraint.setCheckExisting` — `org/h2/command/ddl/AlterDomainAddConstraint.java:101`
- `AlterDomainAddConstraint.setCheckExpression` — `org/h2/command/ddl/AlterDomainAddConstraint.java:93`
- `AlterDomainAddConstraint.setComment` — `org/h2/command/ddl/AlterDomainAddConstraint.java:97`
- `AlterDomainAddConstraint.setConstraintName` — `org/h2/command/ddl/AlterDomainAddConstraint.java:80`

### `AlterDomainDropConstraint` — `org/h2/command/ddl/AlterDomainDropConstraint.java:21`

- `AlterDomainDropConstraint.getType` — `org/h2/command/ddl/AlterDomainDropConstraint.java:50`
- `AlterDomainDropConstraint.setConstraintName` — `org/h2/command/ddl/AlterDomainDropConstraint.java:31`

### `AlterDomainExpressions` — `org/h2/command/ddl/AlterDomainExpressions.java:24`

- `AlterDomainExpressions.getType` — `org/h2/command/ddl/AlterDomainExpressions.java:88`
- `AlterDomainExpressions.setExpression` — `org/h2/command/ddl/AlterDomainExpressions.java:35`

### `AlterDomainRename` — `org/h2/command/ddl/AlterDomainRename.java:19`

- `AlterDomainRename.getType` — `org/h2/command/ddl/AlterDomainRename.java:48`
- `AlterDomainRename.setNewDomainName` — `org/h2/command/ddl/AlterDomainRename.java:27`

### `AlterDomainRenameConstraint` — `org/h2/command/ddl/AlterDomainRenameConstraint.java:22`

- `AlterDomainRenameConstraint.getType` — `org/h2/command/ddl/AlterDomainRenameConstraint.java:55`
- `AlterDomainRenameConstraint.setConstraintName` — `org/h2/command/ddl/AlterDomainRenameConstraint.java:31`
- `AlterDomainRenameConstraint.setNewConstraintName` — `org/h2/command/ddl/AlterDomainRenameConstraint.java:35`

### `AlterIndexRename` — `org/h2/command/ddl/AlterIndexRename.java:21`

- `AlterIndexRename.getType` — `org/h2/command/ddl/AlterIndexRename.java:70`
- `AlterIndexRename.setIfExists` — `org/h2/command/ddl/AlterIndexRename.java:32`
- `AlterIndexRename.setNewName` — `org/h2/command/ddl/AlterIndexRename.java:44`
- `AlterIndexRename.setOldName` — `org/h2/command/ddl/AlterIndexRename.java:40`
- `AlterIndexRename.setOldSchema` — `org/h2/command/ddl/AlterIndexRename.java:36`
- `AlterIndexRename.update` — `org/h2/command/ddl/AlterIndexRename.java:49`

### `AlterSchemaRename` — `org/h2/command/ddl/AlterSchemaRename.java:21`

- `AlterSchemaRename.getType` — `org/h2/command/ddl/AlterSchemaRename.java:61`
- `AlterSchemaRename.setNewName` — `org/h2/command/ddl/AlterSchemaRename.java:34`
- `AlterSchemaRename.setOldSchema` — `org/h2/command/ddl/AlterSchemaRename.java:30`
- `AlterSchemaRename.update` — `org/h2/command/ddl/AlterSchemaRename.java:39`

### `AlterSequence` — `org/h2/command/ddl/AlterSequence.java:20`

- `AlterSequence.getType` — `org/h2/command/ddl/AlterSequence.java:102`
- `AlterSequence.isTransactional` — `org/h2/command/ddl/AlterSequence.java:52`
- `AlterSequence.setColumn` — `org/h2/command/ddl/AlterSequence.java:63`
- `AlterSequence.setIfExists` — `org/h2/command/ddl/AlterSequence.java:39`
- `AlterSequence.setOptions` — `org/h2/command/ddl/AlterSequence.java:47`
- `AlterSequence.setSequenceName` — `org/h2/command/ddl/AlterSequence.java:43`

### `AlterTable` — `org/h2/command/ddl/AlterTable.java:18`

- `AlterTable.setIfTableExists` — `org/h2/command/ddl/AlterTable.java:32`
- `AlterTable.setTableName` — `org/h2/command/ddl/AlterTable.java:28`
- `AlterTable.update` — `org/h2/command/ddl/AlterTable.java:37`

### `AlterTableAddConstraint` — `org/h2/command/ddl/AlterTableAddConstraint.java:41`

- `AlterTableAddConstraint.getConstraintName` — `org/h2/command/ddl/AlterTableAddConstraint.java:448`
- `AlterTableAddConstraint.getIndexColumns` — `org/h2/command/ddl/AlterTableAddConstraint.java:480`
- `AlterTableAddConstraint.getType` — `org/h2/command/ddl/AlterTableAddConstraint.java:464`
- `AlterTableAddConstraint.isSelfReferencing` — `org/h2/command/ddl/AlterTableAddConstraint.java:458`
- `AlterTableAddConstraint.setCheckExisting` — `org/h2/command/ddl/AlterTableAddConstraint.java:511`
- `AlterTableAddConstraint.setCheckExpression` — `org/h2/command/ddl/AlterTableAddConstraint.java:472`
- `AlterTableAddConstraint.setComment` — `org/h2/command/ddl/AlterTableAddConstraint.java:507`
- `AlterTableAddConstraint.setConstraintName` — `org/h2/command/ddl/AlterTableAddConstraint.java:444`
- `AlterTableAddConstraint.setDeleteAction` — `org/h2/command/ddl/AlterTableAddConstraint.java:383`
- `AlterTableAddConstraint.setIndex` — `org/h2/command/ddl/AlterTableAddConstraint.java:499`
- `AlterTableAddConstraint.setIndexColumns` — `org/h2/command/ddl/AlterTableAddConstraint.java:476`
- `AlterTableAddConstraint.setNullsDistinct` — `org/h2/command/ddl/AlterTableAddConstraint.java:468`
- `AlterTableAddConstraint.setPrimaryKeyHash` — `org/h2/command/ddl/AlterTableAddConstraint.java:515`
- `AlterTableAddConstraint.setRefIndex` — `org/h2/command/ddl/AlterTableAddConstraint.java:503`
- `AlterTableAddConstraint.setRefIndexColumns` — `org/h2/command/ddl/AlterTableAddConstraint.java:495`
- `AlterTableAddConstraint.setRefTableName` — `org/h2/command/ddl/AlterTableAddConstraint.java:490`
- `AlterTableAddConstraint.setUpdateAction` — `org/h2/command/ddl/AlterTableAddConstraint.java:387`
- `AlterTableAddConstraint.update` — `org/h2/command/ddl/AlterTableAddConstraint.java:75`

### `AlterTableAlterColumn` — `org/h2/command/ddl/AlterTableAlterColumn.java:58`

- `AlterTableAlterColumn.addColumn` — `org/h2/command/ddl/AlterTableAlterColumn.java:719`
- `AlterTableAlterColumn.getType` — `org/h2/command/ddl/AlterTableAlterColumn.java:710`
- `AlterTableAlterColumn.setAddAfter` — `org/h2/command/ddl/AlterTableAlterColumn.java:106`
- `AlterTableAlterColumn.setAddBefore` — `org/h2/command/ddl/AlterTableAlterColumn.java:102`
- `AlterTableAlterColumn.setAddFirst` — `org/h2/command/ddl/AlterTableAlterColumn.java:98`
- `AlterTableAlterColumn.setBooleanFlag` — `org/h2/command/ddl/AlterTableAlterColumn.java:730`
- `AlterTableAlterColumn.setColumnsToRemove` — `org/h2/command/ddl/AlterTableAlterColumn.java:726`
- `AlterTableAlterColumn.setDefaultExpression` — `org/h2/command/ddl/AlterTableAlterColumn.java:692`
- `AlterTableAlterColumn.setIfNotExists` — `org/h2/command/ddl/AlterTableAlterColumn.java:714`
- `AlterTableAlterColumn.setIfTableExists` — `org/h2/command/ddl/AlterTableAlterColumn.java:83`
- `AlterTableAlterColumn.setNewColumn` — `org/h2/command/ddl/AlterTableAlterColumn.java:705`
- `AlterTableAlterColumn.setOldColumn` — `org/h2/command/ddl/AlterTableAlterColumn.java:91`
- `AlterTableAlterColumn.setSelectivity` — `org/h2/command/ddl/AlterTableAlterColumn.java:683`
- `AlterTableAlterColumn.setTableName` — `org/h2/command/ddl/AlterTableAlterColumn.java:87`
- `AlterTableAlterColumn.setType` — `org/h2/command/ddl/AlterTableAlterColumn.java:679`
- `AlterTableAlterColumn.setUsingExpression` — `org/h2/command/ddl/AlterTableAlterColumn.java:701`
- `AlterTableAlterColumn.update` — `org/h2/command/ddl/AlterTableAlterColumn.java:111`

### `AlterTableDropConstraint` — `org/h2/command/ddl/AlterTableDropConstraint.java:23`

- `AlterTableDropConstraint.getType` — `org/h2/command/ddl/AlterTableDropConstraint.java:78`
- `AlterTableDropConstraint.setConstraintName` — `org/h2/command/ddl/AlterTableDropConstraint.java:36`
- `AlterTableDropConstraint.setDropAction` — `org/h2/command/ddl/AlterTableDropConstraint.java:40`
- `AlterTableDropConstraint.update` — `org/h2/command/ddl/AlterTableDropConstraint.java:45`

### `AlterTableRename` — `org/h2/command/ddl/AlterTableRename.java:20`

- `AlterTableRename.getType` — `org/h2/command/ddl/AlterTableRename.java:47`
- `AlterTableRename.setNewTableName` — `org/h2/command/ddl/AlterTableRename.java:28`
- `AlterTableRename.update` — `org/h2/command/ddl/AlterTableRename.java:33`

### `AlterTableRenameColumn` — `org/h2/command/ddl/AlterTableRenameColumn.java:21`

- `AlterTableRenameColumn.getType` — `org/h2/command/ddl/AlterTableRenameColumn.java:72`
- `AlterTableRenameColumn.setIfExists` — `org/h2/command/ddl/AlterTableRenameColumn.java:31`
- `AlterTableRenameColumn.setNewColumnName` — `org/h2/command/ddl/AlterTableRenameColumn.java:39`
- `AlterTableRenameColumn.setOldColumnName` — `org/h2/command/ddl/AlterTableRenameColumn.java:35`
- `AlterTableRenameColumn.update` — `org/h2/command/ddl/AlterTableRenameColumn.java:44`

### `AlterTableRenameConstraint` — `org/h2/command/ddl/AlterTableRenameConstraint.java:24`

- `AlterTableRenameConstraint.getType` — `org/h2/command/ddl/AlterTableRenameConstraint.java:62`
- `AlterTableRenameConstraint.setConstraintName` — `org/h2/command/ddl/AlterTableRenameConstraint.java:33`
- `AlterTableRenameConstraint.setNewConstraintName` — `org/h2/command/ddl/AlterTableRenameConstraint.java:37`
- `AlterTableRenameConstraint.update` — `org/h2/command/ddl/AlterTableRenameConstraint.java:42`

### `AlterType` — `org/h2/command/ddl/AlterType.java:22`

- `AlterType.getType` — `org/h2/command/ddl/AlterType.java:63`
- `AlterType.setValue` — `org/h2/command/ddl/AlterType.java:30`
- `AlterType.update` — `org/h2/command/ddl/AlterType.java:35`

### `AlterUser` — `org/h2/command/ddl/AlterUser.java:23`

- `AlterUser.getType` — `org/h2/command/ddl/AlterUser.java:101`
- `AlterUser.setAdmin` — `org/h2/command/ddl/AlterUser.java:49`
- `AlterUser.setHash` — `org/h2/command/ddl/AlterUser.java:57`
- `AlterUser.setNewName` — `org/h2/command/ddl/AlterUser.java:41`
- `AlterUser.setPassword` — `org/h2/command/ddl/AlterUser.java:61`
- `AlterUser.setSalt` — `org/h2/command/ddl/AlterUser.java:53`
- `AlterUser.setType` — `org/h2/command/ddl/AlterUser.java:37`
- `AlterUser.setUser` — `org/h2/command/ddl/AlterUser.java:45`
- `AlterUser.update` — `org/h2/command/ddl/AlterUser.java:66`

### `AlterView` — `org/h2/command/ddl/AlterView.java:17`

- `AlterView.getType` — `org/h2/command/ddl/AlterView.java:48`
- `AlterView.setIfExists` — `org/h2/command/ddl/AlterView.java:26`
- `AlterView.setView` — `org/h2/command/ddl/AlterView.java:30`
- `AlterView.update` — `org/h2/command/ddl/AlterView.java:35`

### `Analyze` — `org/h2/command/ddl/Analyze.java:28`

- `Analyze.analyzeTable` — `org/h2/command/ddl/Analyze.java:171`
- `Analyze.getType` — `org/h2/command/ddl/Analyze.java:253`
- `Analyze.setTable` — `org/h2/command/ddl/Analyze.java:143`
- `Analyze.setTop` — `org/h2/command/ddl/Analyze.java:248`
- `Analyze.update` — `org/h2/command/ddl/Analyze.java:148`

### `CommandWithColumns` — `org/h2/command/ddl/CommandWithColumns.java:19`

- `CommandWithColumns.addColumn` — `org/h2/command/ddl/CommandWithColumns.java:36`
- `CommandWithColumns.addConstraintCommand` — `org/h2/command/ddl/CommandWithColumns.java:45`
- `CommandWithColumns.getPrimaryKey` — `org/h2/command/ddl/CommandWithColumns.java:174`

### `CreateAggregate` — `org/h2/command/ddl/CreateAggregate.java:20`

- `CreateAggregate.getType` — `org/h2/command/ddl/CreateAggregate.java:65`
- `CreateAggregate.setForce` — `org/h2/command/ddl/CreateAggregate.java:60`
- `CreateAggregate.setIfNotExists` — `org/h2/command/ddl/CreateAggregate.java:56`
- `CreateAggregate.setJavaClassMethod` — `org/h2/command/ddl/CreateAggregate.java:52`
- `CreateAggregate.setName` — `org/h2/command/ddl/CreateAggregate.java:48`
- `CreateAggregate.update` — `org/h2/command/ddl/CreateAggregate.java:32`

### `CreateConstant` — `org/h2/command/ddl/CreateConstant.java:22`

- `CreateConstant.getType` — `org/h2/command/ddl/CreateConstant.java:63`
- `CreateConstant.setConstantName` — `org/h2/command/ddl/CreateConstant.java:54`
- `CreateConstant.setExpression` — `org/h2/command/ddl/CreateConstant.java:58`
- `CreateConstant.setIfNotExists` — `org/h2/command/ddl/CreateConstant.java:32`

### `CreateDomain` — `org/h2/command/ddl/CreateDomain.java:27`

- `CreateDomain.addConstraintCommand` — `org/h2/command/ddl/CreateDomain.java:124`
- `CreateDomain.getType` — `org/h2/command/ddl/CreateDomain.java:115`
- `CreateDomain.setComment` — `org/h2/command/ddl/CreateDomain.java:72`
- `CreateDomain.setDataType` — `org/h2/command/ddl/CreateDomain.java:56`
- `CreateDomain.setDefaultExpression` — `org/h2/command/ddl/CreateDomain.java:64`
- `CreateDomain.setIfNotExists` — `org/h2/command/ddl/CreateDomain.java:52`
- `CreateDomain.setOnUpdateExpression` — `org/h2/command/ddl/CreateDomain.java:68`
- `CreateDomain.setParentDomain` — `org/h2/command/ddl/CreateDomain.java:60`
- `CreateDomain.setTypeName` — `org/h2/command/ddl/CreateDomain.java:48`

### `CreateFunctionAlias` — `org/h2/command/ddl/CreateFunctionAlias.java:21`

- `CreateFunctionAlias.getType` — `org/h2/command/ddl/CreateFunctionAlias.java:87`
- `CreateFunctionAlias.setAliasName` — `org/h2/command/ddl/CreateFunctionAlias.java:57`
- `CreateFunctionAlias.setDeterministic` — `org/h2/command/ddl/CreateFunctionAlias.java:78`
- `CreateFunctionAlias.setForce` — `org/h2/command/ddl/CreateFunctionAlias.java:74`
- `CreateFunctionAlias.setIfNotExists` — `org/h2/command/ddl/CreateFunctionAlias.java:70`
- `CreateFunctionAlias.setJavaClassMethod` — `org/h2/command/ddl/CreateFunctionAlias.java:66`
- `CreateFunctionAlias.setSource` — `org/h2/command/ddl/CreateFunctionAlias.java:82`
- `CreateFunctionAlias.update` — `org/h2/command/ddl/CreateFunctionAlias.java:35`

### `CreateIndex` — `org/h2/command/ddl/CreateIndex.java:25`

- `CreateIndex.getType` — `org/h2/command/ddl/CreateIndex.java:131`
- `CreateIndex.setComment` — `org/h2/command/ddl/CreateIndex.java:126`
- `CreateIndex.setHash` — `org/h2/command/ddl/CreateIndex.java:118`
- `CreateIndex.setIfNotExists` — `org/h2/command/ddl/CreateIndex.java:45`
- `CreateIndex.setIfTableExists` — `org/h2/command/ddl/CreateIndex.java:41`
- `CreateIndex.setIndexColumns` — `org/h2/command/ddl/CreateIndex.java:57`
- `CreateIndex.setIndexName` — `org/h2/command/ddl/CreateIndex.java:53`
- `CreateIndex.setPrimaryKey` — `org/h2/command/ddl/CreateIndex.java:109`
- `CreateIndex.setSpatial` — `org/h2/command/ddl/CreateIndex.java:122`
- `CreateIndex.setTableName` — `org/h2/command/ddl/CreateIndex.java:49`
- `CreateIndex.setUnique` — `org/h2/command/ddl/CreateIndex.java:113`
- `CreateIndex.update` — `org/h2/command/ddl/CreateIndex.java:62`

### `CreateLinkedTable` — `org/h2/command/ddl/CreateLinkedTable.java:20`

- `CreateLinkedTable.getType` — `org/h2/command/ddl/CreateLinkedTable.java:143`
- `CreateLinkedTable.setAutoCommit` — `org/h2/command/ddl/CreateLinkedTable.java:80`
- `CreateLinkedTable.setComment` — `org/h2/command/ddl/CreateLinkedTable.java:118`
- `CreateLinkedTable.setDriver` — `org/h2/command/ddl/CreateLinkedTable.java:42`
- `CreateLinkedTable.setEmitUpdates` — `org/h2/command/ddl/CreateLinkedTable.java:114`
- `CreateLinkedTable.setFetchSize` — `org/h2/command/ddl/CreateLinkedTable.java:71`
- `CreateLinkedTable.setForce` — `org/h2/command/ddl/CreateLinkedTable.java:122`
- `CreateLinkedTable.setGlobalTemporary` — `org/h2/command/ddl/CreateLinkedTable.java:130`
- `CreateLinkedTable.setIfNotExists` — `org/h2/command/ddl/CreateLinkedTable.java:62`
- `CreateLinkedTable.setOriginalSchema` — `org/h2/command/ddl/CreateLinkedTable.java:138`
- `CreateLinkedTable.setOriginalTable` — `org/h2/command/ddl/CreateLinkedTable.java:46`
- `CreateLinkedTable.setPassword` — `org/h2/command/ddl/CreateLinkedTable.java:50`
- `CreateLinkedTable.setReadOnly` — `org/h2/command/ddl/CreateLinkedTable.java:134`
- `CreateLinkedTable.setTableName` — `org/h2/command/ddl/CreateLinkedTable.java:38`
- `CreateLinkedTable.setTemporary` — `org/h2/command/ddl/CreateLinkedTable.java:126`
- `CreateLinkedTable.setUrl` — `org/h2/command/ddl/CreateLinkedTable.java:54`
- `CreateLinkedTable.setUser` — `org/h2/command/ddl/CreateLinkedTable.java:58`
- `CreateLinkedTable.update` — `org/h2/command/ddl/CreateLinkedTable.java:85`

### `CreateMaterializedView` — `org/h2/command/ddl/CreateMaterializedView.java:22`

- `CreateMaterializedView.getType` — `org/h2/command/ddl/CreateMaterializedView.java:106`
- `CreateMaterializedView.setComment` — `org/h2/command/ddl/CreateMaterializedView.java:43`
- `CreateMaterializedView.setIfNotExists` — `org/h2/command/ddl/CreateMaterializedView.java:51`
- `CreateMaterializedView.setOrReplace` — `org/h2/command/ddl/CreateMaterializedView.java:61`
- `CreateMaterializedView.setSelect` — `org/h2/command/ddl/CreateMaterializedView.java:56`
- `CreateMaterializedView.setSelectSQL` — `org/h2/command/ddl/CreateMaterializedView.java:47`
- `CreateMaterializedView.setViewName` — `org/h2/command/ddl/CreateMaterializedView.java:38`

### `CreateRole` — `org/h2/command/ddl/CreateRole.java:20`

- `CreateRole.getType` — `org/h2/command/ddl/CreateRole.java:58`
- `CreateRole.setIfNotExists` — `org/h2/command/ddl/CreateRole.java:29`
- `CreateRole.setRoleName` — `org/h2/command/ddl/CreateRole.java:33`
- `CreateRole.update` — `org/h2/command/ddl/CreateRole.java:38`

### `CreateSchema` — `org/h2/command/ddl/CreateSchema.java:21`

- `CreateSchema.getType` — `org/h2/command/ddl/CreateSchema.java:70`
- `CreateSchema.setAuthorization` — `org/h2/command/ddl/CreateSchema.java:61`
- `CreateSchema.setIfNotExists` — `org/h2/command/ddl/CreateSchema.java:32`
- `CreateSchema.setSchemaName` — `org/h2/command/ddl/CreateSchema.java:57`
- `CreateSchema.setTableEngineParams` — `org/h2/command/ddl/CreateSchema.java:65`
- `CreateSchema.update` — `org/h2/command/ddl/CreateSchema.java:37`

### `CreateSequence` — `org/h2/command/ddl/CreateSequence.java:19`

- `CreateSequence.getType` — `org/h2/command/ddl/CreateSequence.java:66`
- `CreateSequence.setBelongsToTable` — `org/h2/command/ddl/CreateSequence.java:61`
- `CreateSequence.setIfNotExists` — `org/h2/command/ddl/CreateSequence.java:38`
- `CreateSequence.setOptions` — `org/h2/command/ddl/CreateSequence.java:42`
- `CreateSequence.setSequenceName` — `org/h2/command/ddl/CreateSequence.java:34`

### `CreateSynonym` — `org/h2/command/ddl/CreateSynonym.java:20`

- `CreateSynonym.getType` — `org/h2/command/ddl/CreateSynonym.java:105`
- `CreateSynonym.setComment` — `org/h2/command/ddl/CreateSynonym.java:100`
- `CreateSynonym.setIfNotExists` — `org/h2/command/ddl/CreateSynonym.java:43`
- `CreateSynonym.setName` — `org/h2/command/ddl/CreateSynonym.java:31`
- `CreateSynonym.setOrReplace` — `org/h2/command/ddl/CreateSynonym.java:47`
- `CreateSynonym.setSynonymFor` — `org/h2/command/ddl/CreateSynonym.java:35`
- `CreateSynonym.setSynonymForSchema` — `org/h2/command/ddl/CreateSynonym.java:39`

### `CreateSynonymData` — `org/h2/command/ddl/CreateSynonymData.java:14`


### `CreateTable` — `org/h2/command/ddl/CreateTable.java:29`

- `CreateTable.addColumn` — `org/h2/command/ddl/CreateTable.java:58`
- `CreateTable.getColumns` — `org/h2/command/ddl/CreateTable.java:62`
- `CreateTable.getType` — `org/h2/command/ddl/CreateTable.java:270`
- `CreateTable.setComment` — `org/h2/command/ddl/CreateTable.java:246`
- `CreateTable.setGlobalTemporary` — `org/h2/command/ddl/CreateTable.java:228`
- `CreateTable.setIfNotExists` — `org/h2/command/ddl/CreateTable.java:66`
- `CreateTable.setOnCommitDrop` — `org/h2/command/ddl/CreateTable.java:235`
- `CreateTable.setOnCommitTruncate` — `org/h2/command/ddl/CreateTable.java:242`
- `CreateTable.setPersistData` — `org/h2/command/ddl/CreateTable.java:250`
- `CreateTable.setPersistIndexes` — `org/h2/command/ddl/CreateTable.java:224`
- `CreateTable.setQuery` — `org/h2/command/ddl/CreateTable.java:45`
- `CreateTable.setTableEngine` — `org/h2/command/ddl/CreateTable.java:261`
- `CreateTable.setTableEngineParams` — `org/h2/command/ddl/CreateTable.java:265`
- `CreateTable.setTableName` — `org/h2/command/ddl/CreateTable.java:53`
- `CreateTable.setTemporary` — `org/h2/command/ddl/CreateTable.java:49`
- `CreateTable.setWithNoData` — `org/h2/command/ddl/CreateTable.java:257`
- `CreateTable.update` — `org/h2/command/ddl/CreateTable.java:71`

### `CreateTableData` — `org/h2/command/ddl/CreateTableData.java:17`


### `CreateTrigger` — `org/h2/command/ddl/CreateTrigger.java:22`

- `CreateTrigger.getType` — `org/h2/command/ddl/CreateTrigger.java:141`
- `CreateTrigger.setBefore` — `org/h2/command/ddl/CreateTrigger.java:47`
- `CreateTrigger.setForce` — `org/h2/command/ddl/CreateTrigger.java:132`
- `CreateTrigger.setIfNotExists` — `org/h2/command/ddl/CreateTrigger.java:83`
- `CreateTrigger.setInsteadOf` — `org/h2/command/ddl/CreateTrigger.java:43`
- `CreateTrigger.setNoWait` — `org/h2/command/ddl/CreateTrigger.java:71`
- `CreateTrigger.setOnRollback` — `org/h2/command/ddl/CreateTrigger.java:136`
- `CreateTrigger.setQueueSize` — `org/h2/command/ddl/CreateTrigger.java:67`
- `CreateTrigger.setRowBased` — `org/h2/command/ddl/CreateTrigger.java:63`
- `CreateTrigger.setTableName` — `org/h2/command/ddl/CreateTrigger.java:75`
- `CreateTrigger.setTriggerClassName` — `org/h2/command/ddl/CreateTrigger.java:51`
- `CreateTrigger.setTriggerName` — `org/h2/command/ddl/CreateTrigger.java:79`
- `CreateTrigger.setTriggerSource` — `org/h2/command/ddl/CreateTrigger.java:55`
- `CreateTrigger.setTypeMask` — `org/h2/command/ddl/CreateTrigger.java:59`
- `CreateTrigger.update` — `org/h2/command/ddl/CreateTrigger.java:88`

### `CreateUser` — `org/h2/command/ddl/CreateUser.java:25`

- `CreateUser.getType` — `org/h2/command/ddl/CreateUser.java:139`
- `CreateUser.setAdmin` — `org/h2/command/ddl/CreateUser.java:130`
- `CreateUser.setComment` — `org/h2/command/ddl/CreateUser.java:134`
- `CreateUser.setHash` — `org/h2/command/ddl/CreateUser.java:126`
- `CreateUser.setIfNotExists` — `org/h2/command/ddl/CreateUser.java:39`
- `CreateUser.setPassword` — `org/h2/command/ddl/CreateUser.java:47`
- `CreateUser.setSalt` — `org/h2/command/ddl/CreateUser.java:122`
- `CreateUser.setUserName` — `org/h2/command/ddl/CreateUser.java:43`
- `CreateUser.update` — `org/h2/command/ddl/CreateUser.java:94`

### `CreateView` — `org/h2/command/ddl/CreateView.java:31`

- `CreateView.getType` — `org/h2/command/ddl/CreateView.java:146`
- `CreateView.setColumnNames` — `org/h2/command/ddl/CreateView.java:62`
- `CreateView.setComment` — `org/h2/command/ddl/CreateView.java:66`
- `CreateView.setForce` — `org/h2/command/ddl/CreateView.java:74`
- `CreateView.setIfNotExists` — `org/h2/command/ddl/CreateView.java:54`
- `CreateView.setOrReplace` — `org/h2/command/ddl/CreateView.java:70`
- `CreateView.setQuery` — `org/h2/command/ddl/CreateView.java:50`
- `CreateView.setSelectSQL` — `org/h2/command/ddl/CreateView.java:58`
- `CreateView.setViewName` — `org/h2/command/ddl/CreateView.java:46`

### `DeallocateProcedure` — `org/h2/command/ddl/DeallocateProcedure.java:15`

- `DeallocateProcedure.getType` — `org/h2/command/ddl/DeallocateProcedure.java:34`
- `DeallocateProcedure.setProcedureName` — `org/h2/command/ddl/DeallocateProcedure.java:29`
- `DeallocateProcedure.update` — `org/h2/command/ddl/DeallocateProcedure.java:24`

### `DefineCommand` — `org/h2/command/ddl/DefineCommand.java:16`

- `DefineCommand.isReadOnly` — `org/h2/command/ddl/DefineCommand.java:34`
- `DefineCommand.isRetryable` — `org/h2/command/ddl/DefineCommand.java:53`
- `DefineCommand.isTransactional` — `org/h2/command/ddl/DefineCommand.java:48`
- `DefineCommand.queryMeta` — `org/h2/command/ddl/DefineCommand.java:39`
- `DefineCommand.setTransactional` — `org/h2/command/ddl/DefineCommand.java:43`

### `DropAggregate` — `org/h2/command/ddl/DropAggregate.java:20`

- `DropAggregate.getType` — `org/h2/command/ddl/DropAggregate.java:52`
- `DropAggregate.setIfExists` — `org/h2/command/ddl/DropAggregate.java:47`
- `DropAggregate.setName` — `org/h2/command/ddl/DropAggregate.java:43`

### `DropConstant` — `org/h2/command/ddl/DropConstant.java:20`

- `DropConstant.getType` — `org/h2/command/ddl/DropConstant.java:52`
- `DropConstant.setConstantName` — `org/h2/command/ddl/DropConstant.java:33`
- `DropConstant.setIfExists` — `org/h2/command/ddl/DropConstant.java:29`

### `DropDatabase` — `org/h2/command/ddl/DropDatabase.java:30`

- `DropDatabase.getType` — `org/h2/command/ddl/DropDatabase.java:146`
- `DropDatabase.setDeleteFiles` — `org/h2/command/ddl/DropDatabase.java:141`
- `DropDatabase.setDropAllObjects` — `org/h2/command/ddl/DropDatabase.java:137`
- `DropDatabase.update` — `org/h2/command/ddl/DropDatabase.java:40`

### `DropDomain` — `org/h2/command/ddl/DropDomain.java:26`

- `DropDomain.getType` — `org/h2/command/ddl/DropDomain.java:104`
- `DropDomain.setDropAction` — `org/h2/command/ddl/DropDomain.java:36`

### `DropFunctionAlias` — `org/h2/command/ddl/DropFunctionAlias.java:20`

- `DropFunctionAlias.getType` — `org/h2/command/ddl/DropFunctionAlias.java:52`
- `DropFunctionAlias.setAliasName` — `org/h2/command/ddl/DropFunctionAlias.java:43`
- `DropFunctionAlias.setIfExists` — `org/h2/command/ddl/DropFunctionAlias.java:47`

### `DropIndex` — `org/h2/command/ddl/DropIndex.java:23`

- `DropIndex.getType` — `org/h2/command/ddl/DropIndex.java:80`
- `DropIndex.setIfExists` — `org/h2/command/ddl/DropIndex.java:32`
- `DropIndex.setIndexName` — `org/h2/command/ddl/DropIndex.java:36`
- `DropIndex.update` — `org/h2/command/ddl/DropIndex.java:41`

### `DropMaterializedView` — `org/h2/command/ddl/DropMaterializedView.java:21`

- `DropMaterializedView.getType` — `org/h2/command/ddl/DropMaterializedView.java:68`
- `DropMaterializedView.setIfExists` — `org/h2/command/ddl/DropMaterializedView.java:30`
- `DropMaterializedView.setViewName` — `org/h2/command/ddl/DropMaterializedView.java:34`
- `DropMaterializedView.update` — `org/h2/command/ddl/DropMaterializedView.java:39`

### `DropRole` — `org/h2/command/ddl/DropRole.java:20`

- `DropRole.getType` — `org/h2/command/ddl/DropRole.java:58`
- `DropRole.setIfExists` — `org/h2/command/ddl/DropRole.java:53`
- `DropRole.setRoleName` — `org/h2/command/ddl/DropRole.java:29`
- `DropRole.update` — `org/h2/command/ddl/DropRole.java:34`

### `DropSchema` — `org/h2/command/ddl/DropSchema.java:22`

- `DropSchema.getType` — `org/h2/command/ddl/DropSchema.java:79`
- `DropSchema.setDropAction` — `org/h2/command/ddl/DropSchema.java:74`
- `DropSchema.setIfExists` — `org/h2/command/ddl/DropSchema.java:70`
- `DropSchema.setSchemaName` — `org/h2/command/ddl/DropSchema.java:34`
- `DropSchema.update` — `org/h2/command/ddl/DropSchema.java:39`

### `DropSequence` — `org/h2/command/ddl/DropSequence.java:19`

- `DropSequence.getType` — `org/h2/command/ddl/DropSequence.java:53`
- `DropSequence.setIfExists` — `org/h2/command/ddl/DropSequence.java:28`
- `DropSequence.setSequenceName` — `org/h2/command/ddl/DropSequence.java:32`

### `DropSynonym` — `org/h2/command/ddl/DropSynonym.java:19`

- `DropSynonym.getType` — `org/h2/command/ddl/DropSynonym.java:50`
- `DropSynonym.setIfExists` — `org/h2/command/ddl/DropSynonym.java:45`
- `DropSynonym.setSynonymName` — `org/h2/command/ddl/DropSynonym.java:28`

### `DropTable` — `org/h2/command/ddl/DropTable.java:30`

- `DropTable.addTable` — `org/h2/command/ddl/DropTable.java:54`
- `DropTable.getType` — `org/h2/command/ddl/DropTable.java:140`
- `DropTable.setDropAction` — `org/h2/command/ddl/DropTable.java:135`
- `DropTable.setIfExists` — `org/h2/command/ddl/DropTable.java:44`
- `DropTable.update` — `org/h2/command/ddl/DropTable.java:128`

### `DropTrigger` — `org/h2/command/ddl/DropTrigger.java:22`

- `DropTrigger.getType` — `org/h2/command/ddl/DropTrigger.java:56`
- `DropTrigger.setIfExists` — `org/h2/command/ddl/DropTrigger.java:31`
- `DropTrigger.setTriggerName` — `org/h2/command/ddl/DropTrigger.java:35`
- `DropTrigger.update` — `org/h2/command/ddl/DropTrigger.java:40`

### `DropUser` — `org/h2/command/ddl/DropUser.java:20`

- `DropUser.getType` — `org/h2/command/ddl/DropUser.java:70`
- `DropUser.isTransactional` — `org/h2/command/ddl/DropUser.java:65`
- `DropUser.setIfExists` — `org/h2/command/ddl/DropUser.java:29`
- `DropUser.setUserName` — `org/h2/command/ddl/DropUser.java:33`
- `DropUser.update` — `org/h2/command/ddl/DropUser.java:38`

### `DropView` — `org/h2/command/ddl/DropView.java:24`

- `DropView.getType` — `org/h2/command/ddl/DropView.java:84`
- `DropView.setDropAction` — `org/h2/command/ddl/DropView.java:41`
- `DropView.setIfExists` — `org/h2/command/ddl/DropView.java:37`
- `DropView.setViewName` — `org/h2/command/ddl/DropView.java:45`
- `DropView.update` — `org/h2/command/ddl/DropView.java:50`

### `GrantRevoke` — `org/h2/command/ddl/GrantRevoke.java:32`

- `GrantRevoke.addRight` — `org/h2/command/ddl/GrantRevoke.java:54`
- `GrantRevoke.addRoleName` — `org/h2/command/ddl/GrantRevoke.java:63`
- `GrantRevoke.addTable` — `org/h2/command/ddl/GrantRevoke.java:211`
- `GrantRevoke.getType` — `org/h2/command/ddl/GrantRevoke.java:225`
- `GrantRevoke.isTransactional` — `org/h2/command/ddl/GrantRevoke.java:202`
- `GrantRevoke.setGranteeName` — `org/h2/command/ddl/GrantRevoke.java:70`
- `GrantRevoke.setOperationType` — `org/h2/command/ddl/GrantRevoke.java:45`
- `GrantRevoke.setSchema` — `org/h2/command/ddl/GrantRevoke.java:220`
- `GrantRevoke.update` — `org/h2/command/ddl/GrantRevoke.java:79`

### `PrepareProcedure` — `org/h2/command/ddl/PrepareProcedure.java:20`

- `PrepareProcedure.checkParameters` — `org/h2/command/ddl/PrepareProcedure.java:30`
- `PrepareProcedure.getParameters` — `org/h2/command/ddl/PrepareProcedure.java:53`
- `PrepareProcedure.getType` — `org/h2/command/ddl/PrepareProcedure.java:58`
- `PrepareProcedure.setPrepared` — `org/h2/command/ddl/PrepareProcedure.java:48`
- `PrepareProcedure.setProcedureName` — `org/h2/command/ddl/PrepareProcedure.java:44`
- `PrepareProcedure.update` — `org/h2/command/ddl/PrepareProcedure.java:35`

### `RefreshMaterializedView` — `org/h2/command/ddl/RefreshMaterializedView.java:18`

- `RefreshMaterializedView.getType` — `org/h2/command/ddl/RefreshMaterializedView.java:51`
- `RefreshMaterializedView.setView` — `org/h2/command/ddl/RefreshMaterializedView.java:26`

### `SchemaCommand` — `org/h2/command/ddl/SchemaCommand.java:14`


### `SequenceOptions` — `org/h2/command/ddl/SequenceOptions.java:22`

- `SequenceOptions.getBounds` — `org/h2/command/ddl/SequenceOptions.java:241`
- `SequenceOptions.getCacheSize` — `org/h2/command/ddl/SequenceOptions.java:346`
- `SequenceOptions.getCycle` — `org/h2/command/ddl/SequenceOptions.java:327`
- `SequenceOptions.getDataType` — `org/h2/command/ddl/SequenceOptions.java:76`
- `SequenceOptions.getIncrement` — `org/h2/command/ddl/SequenceOptions.java:161`
- `SequenceOptions.getMaxValue` — `org/h2/command/ddl/SequenceOptions.java:181`
- `SequenceOptions.getMinValue` — `org/h2/command/ddl/SequenceOptions.java:208`
- `SequenceOptions.getRestartValue` — `org/h2/command/ddl/SequenceOptions.java:140`
- `SequenceOptions.getStartValue` — `org/h2/command/ddl/SequenceOptions.java:118`
- `SequenceOptions.setCacheSize` — `org/h2/command/ddl/SequenceOptions.java:355`
- `SequenceOptions.setCycle` — `org/h2/command/ddl/SequenceOptions.java:336`
- `SequenceOptions.setDataType` — `org/h2/command/ddl/SequenceOptions.java:108`
- `SequenceOptions.setIncrement` — `org/h2/command/ddl/SequenceOptions.java:170`
- `SequenceOptions.setMaxValue` — `org/h2/command/ddl/SequenceOptions.java:197`
- `SequenceOptions.setMinValue` — `org/h2/command/ddl/SequenceOptions.java:224`
- `SequenceOptions.setRestartValue` — `org/h2/command/ddl/SequenceOptions.java:151`
- `SequenceOptions.setStartValue` — `org/h2/command/ddl/SequenceOptions.java:127`

### `SetComment` — `org/h2/command/ddl/SetComment.java:23`

- `SetComment.getType` — `org/h2/command/ddl/SetComment.java:185`
- `SetComment.setColumn` — `org/h2/command/ddl/SetComment.java:180`
- `SetComment.setColumnName` — `org/h2/command/ddl/SetComment.java:172`
- `SetComment.setCommentExpression` — `org/h2/command/ddl/SetComment.java:160`
- `SetComment.setObjectName` — `org/h2/command/ddl/SetComment.java:164`
- `SetComment.setObjectType` — `org/h2/command/ddl/SetComment.java:168`
- `SetComment.setSchemaName` — `org/h2/command/ddl/SetComment.java:176`
- `SetComment.update` — `org/h2/command/ddl/SetComment.java:37`

### `TruncateTable` — `org/h2/command/ddl/TruncateTable.java:21`

- `TruncateTable.getType` — `org/h2/command/ddl/TruncateTable.java:60`
- `TruncateTable.setRestart` — `org/h2/command/ddl/TruncateTable.java:35`
- `TruncateTable.setTable` — `org/h2/command/ddl/TruncateTable.java:31`
- `TruncateTable.update` — `org/h2/command/ddl/TruncateTable.java:40`

## org.h2.command.dml

### `AlterTableSet` — `org/h2/command/dml/AlterTableSet.java:21`

- `AlterTableSet.getType` — `org/h2/command/dml/AlterTableSet.java:76`
- `AlterTableSet.isTransactional` — `org/h2/command/dml/AlterTableSet.java:41`
- `AlterTableSet.setCheckExisting` — `org/h2/command/dml/AlterTableSet.java:36`
- `AlterTableSet.setIfTableExists` — `org/h2/command/dml/AlterTableSet.java:45`
- `AlterTableSet.setTableName` — `org/h2/command/dml/AlterTableSet.java:49`
- `AlterTableSet.update` — `org/h2/command/dml/AlterTableSet.java:54`

### `BackupCommand` — `org/h2/command/dml/BackupCommand.java:29`

- `BackupCommand.correctFileName` — `org/h2/command/dml/BackupCommand.java:93`
- `BackupCommand.getType` — `org/h2/command/dml/BackupCommand.java:112`
- `BackupCommand.isTransactional` — `org/h2/command/dml/BackupCommand.java:83`
- `BackupCommand.needRecompile` — `org/h2/command/dml/BackupCommand.java:102`
- `BackupCommand.queryMeta` — `org/h2/command/dml/BackupCommand.java:107`
- `BackupCommand.setFileName` — `org/h2/command/dml/BackupCommand.java:37`
- `BackupCommand.update` — `org/h2/command/dml/BackupCommand.java:42`

### `Call` — `org/h2/command/dml/Call.java:25`

- `Call.getType` — `org/h2/command/dml/Call.java:122`
- `Call.isCacheable` — `org/h2/command/dml/Call.java:127`
- `Call.isQuery` — `org/h2/command/dml/Call.java:106`
- `Call.isReadOnly` — `org/h2/command/dml/Call.java:116`
- `Call.isTransactional` — `org/h2/command/dml/Call.java:111`
- `Call.prepare` — `org/h2/command/dml/Call.java:76`
- `Call.query` — `org/h2/command/dml/Call.java:64`
- `Call.queryMeta` — `org/h2/command/dml/Call.java:38`
- `Call.setExpression` — `org/h2/command/dml/Call.java:97`
- `Call.setTableFunction` — `org/h2/command/dml/Call.java:101`
- `Call.update` — `org/h2/command/dml/Call.java:46`

### `CommandWithValues` — `org/h2/command/dml/CommandWithValues.java:17`

- `CommandWithValues.addRow` — `org/h2/command/dml/CommandWithValues.java:40`

### `DataChangeStatement` — `org/h2/command/dml/DataChangeStatement.java:21`

- `DataChangeStatement.getStatementName` — `org/h2/command/dml/DataChangeStatement.java:51`
- `DataChangeStatement.getTable` — `org/h2/command/dml/DataChangeStatement.java:58`
- `DataChangeStatement.isCacheable` — `org/h2/command/dml/DataChangeStatement.java:71`
- `DataChangeStatement.isTransactional` — `org/h2/command/dml/DataChangeStatement.java:61`
- `DataChangeStatement.prepare` — `org/h2/command/dml/DataChangeStatement.java:36`
- `DataChangeStatement.queryMeta` — `org/h2/command/dml/DataChangeStatement.java:66`
- `DataChangeStatement.update` — `org/h2/command/dml/DataChangeStatement.java:76`

### `Delete` — `org/h2/command/dml/Delete.java:33`

- `Delete.collectDependencies` — `org/h2/command/dml/Delete.java:122`
- `Delete.getPlanSQL` — `org/h2/command/dml/Delete.java:90`
- `Delete.getStatementName` — `org/h2/command/dml/Delete.java:117`
- `Delete.getType` — `org/h2/command/dml/Delete.java:112`
- `Delete.update` — `org/h2/command/dml/Delete.java:41`

### `ExecuteImmediate` — `org/h2/command/dml/ExecuteImmediate.java:20`

- `ExecuteImmediate.getType` — `org/h2/command/dml/ExecuteImmediate.java:48`
- `ExecuteImmediate.isTransactional` — `org/h2/command/dml/ExecuteImmediate.java:43`
- `ExecuteImmediate.queryMeta` — `org/h2/command/dml/ExecuteImmediate.java:53`
- `ExecuteImmediate.update` — `org/h2/command/dml/ExecuteImmediate.java:30`

### `ExecuteProcedure` — `org/h2/command/dml/ExecuteProcedure.java:23`

- `ExecuteProcedure.getType` — `org/h2/command/dml/ExecuteProcedure.java:89`
- `ExecuteProcedure.isQuery` — `org/h2/command/dml/ExecuteProcedure.java:58`
- `ExecuteProcedure.isTransactional` — `org/h2/command/dml/ExecuteProcedure.java:78`
- `ExecuteProcedure.query` — `org/h2/command/dml/ExecuteProcedure.java:71`
- `ExecuteProcedure.queryMeta` — `org/h2/command/dml/ExecuteProcedure.java:83`
- `ExecuteProcedure.setExpression` — `org/h2/command/dml/ExecuteProcedure.java:42`
- `ExecuteProcedure.setProcedure` — `org/h2/command/dml/ExecuteProcedure.java:32`
- `ExecuteProcedure.update` — `org/h2/command/dml/ExecuteProcedure.java:64`

### `Explain` — `org/h2/command/dml/Explain.java:31`

- `Explain.collectDependencies` — `org/h2/command/dml/Explain.java:152`
- `Explain.getCommand` — `org/h2/command/dml/Explain.java:45`
- `Explain.getType` — `org/h2/command/dml/Explain.java:147`
- `Explain.isQuery` — `org/h2/command/dml/Explain.java:132`
- `Explain.isReadOnly` — `org/h2/command/dml/Explain.java:142`
- `Explain.isTransactional` — `org/h2/command/dml/Explain.java:137`
- `Explain.prepare` — `org/h2/command/dml/Explain.java:50`
- `Explain.query` — `org/h2/command/dml/Explain.java:72`
- `Explain.queryMeta` — `org/h2/command/dml/Explain.java:59`
- `Explain.setCommand` — `org/h2/command/dml/Explain.java:41`
- `Explain.setExecuteCommand` — `org/h2/command/dml/Explain.java:54`

### `Help` — `org/h2/command/dml/Help.java:33`

- `Help.getTable` — `org/h2/command/dml/Help.java:130`
- `Help.getType` — `org/h2/command/dml/Help.java:154`
- `Help.isCacheable` — `org/h2/command/dml/Help.java:159`
- `Help.isQuery` — `org/h2/command/dml/Help.java:139`
- `Help.isReadOnly` — `org/h2/command/dml/Help.java:149`
- `Help.isTransactional` — `org/h2/command/dml/Help.java:144`
- `Help.processHelpText` — `org/h2/command/dml/Help.java:104`
- `Help.query` — `org/h2/command/dml/Help.java:59`
- `Help.queryMeta` — `org/h2/command/dml/Help.java:52`
- `Help.stripAnnotationsFromSyntax` — `org/h2/command/dml/Help.java:92`

### `Insert` — `org/h2/command/dml/Insert.java:44`

- `Insert.addAssignmentForDuplicate` — `org/h2/command/dml/Insert.java:121`
- `Insert.addRow` — `org/h2/command/dml/Insert.java:223`
- `Insert.collectDependencies` — `org/h2/command/dml/Insert.java:442`
- `Insert.getOnDuplicateKeyValue` — `org/h2/command/dml/Insert.java:437`
- `Insert.getPlanSQL` — `org/h2/command/dml/Insert.java:256`
- `Insert.getRowCount` — `org/h2/command/dml/Insert.java:245`
- `Insert.getStatementName` — `org/h2/command/dml/Insert.java:322`
- `Insert.getTable` — `org/h2/command/dml/Insert.java:84`
- `Insert.getType` — `org/h2/command/dml/Insert.java:317`
- `Insert.isCacheable` — `org/h2/command/dml/Insert.java:331`
- `Insert.limitsWereApplied` — `org/h2/command/dml/Insert.java:251`
- `Insert.setColumns` — `org/h2/command/dml/Insert.java:92`
- `Insert.setCommand` — `org/h2/command/dml/Insert.java:76`
- `Insert.setIgnore` — `org/h2/command/dml/Insert.java:102`
- `Insert.setInsertFromSelect` — `org/h2/command/dml/Insert.java:326`
- `Insert.setOverridingSystem` — `org/h2/command/dml/Insert.java:110`
- `Insert.setQuery` — `org/h2/command/dml/Insert.java:106`
- `Insert.setTable` — `org/h2/command/dml/Insert.java:88`
- `Insert.update` — `org/h2/command/dml/Insert.java:131`

### `Merge` — `org/h2/command/dml/Merge.java:43`

- `Merge.collectDependencies` — `org/h2/command/dml/Merge.java:360`
- `Merge.getPlanSQL` — `org/h2/command/dml/Merge.java:252`
- `Merge.getStatementName` — `org/h2/command/dml/Merge.java:355`
- `Merge.getTable` — `org/h2/command/dml/Merge.java:67`
- `Merge.getType` — `org/h2/command/dml/Merge.java:350`
- `Merge.setColumns` — `org/h2/command/dml/Merge.java:75`
- `Merge.setCommand` — `org/h2/command/dml/Merge.java:59`
- `Merge.setKeys` — `org/h2/command/dml/Merge.java:79`
- `Merge.setQuery` — `org/h2/command/dml/Merge.java:83`
- `Merge.setTable` — `org/h2/command/dml/Merge.java:71`
- `Merge.update` — `org/h2/command/dml/Merge.java:88`

### `MergeUsing` — `org/h2/command/dml/MergeUsing.java:42`

- `MergeUsing.addWhen` — `org/h2/command/dml/MergeUsing.java:281`
- `MergeUsing.collectDependencies` — `org/h2/command/dml/MergeUsing.java:311`
- `MergeUsing.getOnCondition` — `org/h2/command/dml/MergeUsing.java:268`
- `MergeUsing.getPlanSQL` — `org/h2/command/dml/MergeUsing.java:206`
- `MergeUsing.getSQL` — `org/h2/command/dml/MergeUsing.java:403`
- `MergeUsing.getSourceTableFilter` — `org/h2/command/dml/MergeUsing.java:260`
- `MergeUsing.getStatementName` — `org/h2/command/dml/MergeUsing.java:306`
- `MergeUsing.getTable` — `org/h2/command/dml/MergeUsing.java:286`
- `MergeUsing.getTargetTableFilter` — `org/h2/command/dml/MergeUsing.java:294`
- `MergeUsing.getType` — `org/h2/command/dml/MergeUsing.java:301`
- `MergeUsing.getWhen` — `org/h2/command/dml/MergeUsing.java:272`
- `MergeUsing.setAndCondition` — `org/h2/command/dml/MergeUsing.java:339`
- `MergeUsing.setOnCondition` — `org/h2/command/dml/MergeUsing.java:264`
- `MergeUsing.setSetClauseList` — `org/h2/command/dml/MergeUsing.java:454`
- `MergeUsing.setSourceTableFilter` — `org/h2/command/dml/MergeUsing.java:256`
- `MergeUsing.setTargetTableFilter` — `org/h2/command/dml/MergeUsing.java:290`
- `MergeUsing.update` — `org/h2/command/dml/MergeUsing.java:82`

### `NoOperation` — `org/h2/command/dml/NoOperation.java:16`

- `NoOperation.getType` — `org/h2/command/dml/NoOperation.java:48`
- `NoOperation.isReadOnly` — `org/h2/command/dml/NoOperation.java:38`
- `NoOperation.isTransactional` — `org/h2/command/dml/NoOperation.java:28`
- `NoOperation.needRecompile` — `org/h2/command/dml/NoOperation.java:33`
- `NoOperation.queryMeta` — `org/h2/command/dml/NoOperation.java:43`
- `NoOperation.update` — `org/h2/command/dml/NoOperation.java:23`

### `RunScriptCommand` — `org/h2/command/dml/RunScriptCommand.java:25`

- `RunScriptCommand.getType` — `org/h2/command/dml/RunScriptCommand.java:165`
- `RunScriptCommand.queryMeta` — `org/h2/command/dml/RunScriptCommand.java:160`
- `RunScriptCommand.setCharset` — `org/h2/command/dml/RunScriptCommand.java:127`
- `RunScriptCommand.setFrom1X` — `org/h2/command/dml/RunScriptCommand.java:155`
- `RunScriptCommand.setQuirksMode` — `org/h2/command/dml/RunScriptCommand.java:137`
- `RunScriptCommand.setVariableBinary` — `org/h2/command/dml/RunScriptCommand.java:148`
- `RunScriptCommand.update` — `org/h2/command/dml/RunScriptCommand.java:47`

### `ScriptCommand` — `org/h2/command/dml/ScriptCommand.java:74`

- `ScriptCommand.close` — `org/h2/command/dml/ScriptCommand.java:677`
- `ScriptCommand.collectDependencies` — `org/h2/command/dml/ScriptCommand.java:119`
- `ScriptCommand.combineBlob` — `org/h2/command/dml/ScriptCommand.java:642`
- `ScriptCommand.combineClob` — `org/h2/command/dml/ScriptCommand.java:700`
- `ScriptCommand.getType` — `org/h2/command/dml/ScriptCommand.java:853`
- `ScriptCommand.isQuery` — `org/h2/command/dml/ScriptCommand.java:114`
- `ScriptCommand.query` — `org/h2/command/dml/ScriptCommand.java:174`
- `ScriptCommand.queryMeta` — `org/h2/command/dml/ScriptCommand.java:162`
- `ScriptCommand.read` — `org/h2/command/dml/ScriptCommand.java:652`
- `ScriptCommand.setCharset` — `org/h2/command/dml/ScriptCommand.java:848`
- `ScriptCommand.setData` — `org/h2/command/dml/ScriptCommand.java:141`
- `ScriptCommand.setDrop` — `org/h2/command/dml/ScriptCommand.java:157`
- `ScriptCommand.setLobBlockSize` — `org/h2/command/dml/ScriptCommand.java:153`
- `ScriptCommand.setPasswords` — `org/h2/command/dml/ScriptCommand.java:145`
- `ScriptCommand.setSchemaNames` — `org/h2/command/dml/ScriptCommand.java:133`
- `ScriptCommand.setSettings` — `org/h2/command/dml/ScriptCommand.java:149`
- `ScriptCommand.setSimple` — `org/h2/command/dml/ScriptCommand.java:836`
- `ScriptCommand.setTables` — `org/h2/command/dml/ScriptCommand.java:137`
- `ScriptCommand.setVersion` — `org/h2/command/dml/ScriptCommand.java:844`
- `ScriptCommand.setWithColumns` — `org/h2/command/dml/ScriptCommand.java:840`

### `Set` — `org/h2/command/dml/Set.java:42`

- `Set.getType` — `org/h2/command/dml/Set.java:647`
- `Set.isTransactional` — `org/h2/command/dml/Set.java:59`
- `Set.needRecompile` — `org/h2/command/dml/Set.java:633`
- `Set.queryMeta` — `org/h2/command/dml/Set.java:638`
- `Set.setExpression` — `org/h2/command/dml/Set.java:593`
- `Set.setInt` — `org/h2/command/dml/Set.java:589`
- `Set.setString` — `org/h2/command/dml/Set.java:54`
- `Set.setStringArray` — `org/h2/command/dml/Set.java:642`
- `Set.update` — `org/h2/command/dml/Set.java:85`

### `SetClauseList` — `org/h2/command/dml/SetClauseList.java:36`

- `SetClauseList.addMultiple` — `org/h2/command/dml/SetClauseList.java:82`
- `SetClauseList.addSingle` — `org/h2/command/dml/SetClauseList.java:58`
- `SetClauseList.getSQL` — `org/h2/command/dml/SetClauseList.java:239`

### `SetSessionCharacteristics` — `org/h2/command/dml/SetSessionCharacteristics.java:17`

- `SetSessionCharacteristics.getType` — `org/h2/command/dml/SetSessionCharacteristics.java:48`
- `SetSessionCharacteristics.isTransactional` — `org/h2/command/dml/SetSessionCharacteristics.java:27`
- `SetSessionCharacteristics.needRecompile` — `org/h2/command/dml/SetSessionCharacteristics.java:38`
- `SetSessionCharacteristics.queryMeta` — `org/h2/command/dml/SetSessionCharacteristics.java:43`
- `SetSessionCharacteristics.update` — `org/h2/command/dml/SetSessionCharacteristics.java:32`

### `SetTypes` — `org/h2/command/dml/SetTypes.java:13`

- `SetTypes.getType` — `org/h2/command/dml/SetTypes.java:310`
- `SetTypes.getTypeName` — `org/h2/command/dml/SetTypes.java:324`
- `SetTypes.getTypes` — `org/h2/command/dml/SetTypes.java:314`

### `TransactionCommand` — `org/h2/command/dml/TransactionCommand.java:18`

- `TransactionCommand.getType` — `org/h2/command/dml/TransactionCommand.java:121`
- `TransactionCommand.isCacheable` — `org/h2/command/dml/TransactionCommand.java:126`
- `TransactionCommand.isTransactional` — `org/h2/command/dml/TransactionCommand.java:102`
- `TransactionCommand.needRecompile` — `org/h2/command/dml/TransactionCommand.java:107`
- `TransactionCommand.queryMeta` — `org/h2/command/dml/TransactionCommand.java:116`
- `TransactionCommand.setSavepointName` — `org/h2/command/dml/TransactionCommand.java:29`
- `TransactionCommand.setTransactionName` — `org/h2/command/dml/TransactionCommand.java:111`
- `TransactionCommand.update` — `org/h2/command/dml/TransactionCommand.java:34`

### `Update` — `org/h2/command/dml/Update.java:34`

- `Update.collectDependencies` — `org/h2/command/dml/Update.java:138`
- `Update.getOnDuplicateKeyInsert` — `org/h2/command/dml/Update.java:146`
- `Update.getPlanSQL` — `org/h2/command/dml/Update.java:104`
- `Update.getStatementName` — `org/h2/command/dml/Update.java:133`
- `Update.getType` — `org/h2/command/dml/Update.java:128`
- `Update.setSetClauseList` — `org/h2/command/dml/Update.java:44`
- `Update.update` — `org/h2/command/dml/Update.java:49`

## org.h2.command.query

### `AllColumnsForPlan` — `org/h2/command/query/AllColumnsForPlan.java:20`

- `AllColumnsForPlan.add` — `org/h2/command/query/AllColumnsForPlan.java:34`
- `AllColumnsForPlan.get` — `org/h2/command/query/AllColumnsForPlan.java:50`

### `ForUpdate` — `org/h2/command/query/ForUpdate.java:15`

- `ForUpdate.getSQL` — `org/h2/command/query/ForUpdate.java:106`
- `ForUpdate.getTimeoutMillis` — `org/h2/command/query/ForUpdate.java:101`
- `ForUpdate.getType` — `org/h2/command/query/ForUpdate.java:90`
- `ForUpdate.wait` — `org/h2/command/query/ForUpdate.java:66`

### `Query` — `org/h2/command/query/Query.java:58`

- `Query.addGlobalCondition` — `org/h2/command/query/Query.java:368`
- `Query.allowGlobalConditions` — `org/h2/command/query/Query.java:378`
- `Query.collectDependencies` — `org/h2/command/query/Query.java:1163`
- `Query.disableCache` — `org/h2/command/query/Query.java:480`
- `Query.exists` — `org/h2/command/query/Query.java:587`
- `Query.fireBeforeSelectTriggers` — `org/h2/command/query/Query.java:405`
- `Query.getColumnCount` — `org/h2/command/query/Query.java:323`
- `Query.getCost` — `org/h2/command/query/Query.java:263`
- `Query.getCostAsExpression` — `org/h2/command/query/Query.java:272`
- `Query.getExpressions` — `org/h2/command/query/Query.java:254`
- `Query.getFetch` — `org/h2/command/query/Query.java:889`
- `Query.getForUpdate` — `org/h2/command/query/Query.java:307`
- `Query.getIfSingleRow` — `org/h2/command/query/Query.java:1220`
- `Query.getMaxDataModificationId` — `org/h2/command/query/Query.java:921`
- `Query.getOffset` — `org/h2/command/query/Query.java:881`
- `Query.getOuterQueryScope` — `org/h2/command/query/Query.java:932`
- `Query.getRowDataType` — `org/h2/command/query/Query.java:332`
- `Query.getTables` — `org/h2/command/query/Query.java:283`
- `Query.getType` — `org/h2/command/query/Query.java:873`
- `Query.hasOrder` — `org/h2/command/query/Query.java:299`
- `Query.init` — `org/h2/command/query/Query.java:230`
- `Query.invalidateCachedResult` — `org/h2/command/query/Query.java:1230`
- `Query.isAnyDistinct` — `org/h2/command/query/Query.java:428`
- `Query.isConstantQuery` — `org/h2/command/query/Query.java:1209`

### `QueryOrderBy` — `org/h2/command/query/QueryOrderBy.java:14`

- `QueryOrderBy.getSQL` — `org/h2/command/query/QueryOrderBy.java:39`

### `Select` — `org/h2/command/query/Select.java:80`

- `Select.addCondition` — `org/h2/command/query/Select.java:316`
- `Select.addGlobalCondition` — `org/h2/command/query/Select.java:1694`
- `Select.addTableFilter` — `org/h2/command/query/Select.java:180`
- `Select.addWindow` — `org/h2/command/query/Select.java:294`
- `Select.allowGlobalConditions` — `org/h2/command/query/Select.java:1824`
- `Select.fireBeforeSelectTriggers` — `org/h2/command/query/Select.java:1403`
- `Select.getCondition` — `org/h2/command/query/Select.java:324`
- `Select.getCost` — `org/h2/command/query/Select.java:1389`
- `Select.getForUpdate` — `org/h2/command/query/Select.java:1619`
- `Select.getGroupBy` — `org/h2/command/query/Select.java:238`
- `Select.getGroupDataIfCurrent` — `org/h2/command/query/Select.java:256`
- `Select.getHaving` — `org/h2/command/query/Select.java:1602`
- `Select.getIfSingleRow` — `org/h2/command/query/Select.java:1856`
- `Select.getParentSelect` — `org/h2/command/query/Select.java:1837`
- `Select.getPlanSQL` — `org/h2/command/query/Select.java:1466`
- `Select.getQualify` — `org/h2/command/query/Select.java:1610`
- `Select.getSortOrder` — `org/h2/command/query/Select.java:1828`
- `Select.getTables` — `org/h2/command/query/Select.java:1394`
- `Select.getTopTableFilter` — `org/h2/command/query/Select.java:1614`
- `Select.getVisibleColumnCount` — `org/h2/command/query/Select.java:1895`
- `Select.getWindow` — `org/h2/command/query/Select.java:307`
- `Select.init` — `org/h2/command/query/Select.java:1051`
- `Select.isAnyDistinct` — `org/h2/command/query/Select.java:283`
- `Select.isCacheable` — `org/h2/command/query/Select.java:1819`

### `SelectGroups` — `org/h2/command/query/SelectGroups.java:45`

- `SelectGroups.done` — `org/h2/command/query/SelectGroups.java:114`
- `SelectGroups.getCurrentGroupExprData` — `org/h2/command/query/SelectGroups.java:283`
- `SelectGroups.getCurrentGroupRowId` — `org/h2/command/query/SelectGroups.java:377`
- `SelectGroups.getInstance` — `org/h2/command/query/SelectGroups.java:246`
- `SelectGroups.getWindowExprData` — `org/h2/command/query/SelectGroups.java:333`
- `SelectGroups.isCurrentGroup` — `org/h2/command/query/SelectGroups.java:272`
- `SelectGroups.next` — `org/h2/command/query/SelectGroups.java:123`
- `SelectGroups.nextLazyGroup` — `org/h2/command/query/SelectGroups.java:432`
- `SelectGroups.nextLazyRow` — `org/h2/command/query/SelectGroups.java:439`
- `SelectGroups.nextSource` — `org/h2/command/query/SelectGroups.java:81`
- `SelectGroups.remove` — `org/h2/command/query/SelectGroups.java:134`
- `SelectGroups.reset` — `org/h2/command/query/SelectGroups.java:73`
- `SelectGroups.resetLazy` — `org/h2/command/query/SelectGroups.java:141`
- `SelectGroups.setCurrentGroupExprData` — `org/h2/command/query/SelectGroups.java:299`
- `SelectGroups.setWindowExprData` — `org/h2/command/query/SelectGroups.java:352`

### `SelectListColumnResolver` — `org/h2/command/query/SelectListColumnResolver.java:29`

- `SelectListColumnResolver.findColumn` — `org/h2/command/query/SelectListColumnResolver.java:55`
- `SelectListColumnResolver.getColumns` — `org/h2/command/query/SelectListColumnResolver.java:50`
- `SelectListColumnResolver.getSelect` — `org/h2/command/query/SelectListColumnResolver.java:66`
- `SelectListColumnResolver.getValue` — `org/h2/command/query/SelectListColumnResolver.java:71`
- `SelectListColumnResolver.optimize` — `org/h2/command/query/SelectListColumnResolver.java:76`

### `SelectUnion` — `org/h2/command/query/SelectUnion.java:33`

- `SelectUnion.addGlobalCondition` — `org/h2/command/query/SelectUnion.java:325`
- `SelectUnion.allowGlobalConditions` — `org/h2/command/query/SelectUnion.java:391`
- `SelectUnion.close` — `org/h2/command/query/SelectUnion.java:448`
- `SelectUnion.fireBeforeSelectTriggers` — `org/h2/command/query/SelectUnion.java:385`
- `SelectUnion.getCost` — `org/h2/command/query/SelectUnion.java:282`
- `SelectUnion.getEmptyResult` — `org/h2/command/query/SelectUnion.java:112`
- `SelectUnion.getForUpdate` — `org/h2/command/query/SelectUnion.java:301`
- `SelectUnion.getLeft` — `org/h2/command/query/SelectUnion.java:87`
- `SelectUnion.getPlanSQL` — `org/h2/command/query/SelectUnion.java:346`
- `SelectUnion.getRight` — `org/h2/command/query/SelectUnion.java:91`
- `SelectUnion.getTables` — `org/h2/command/query/SelectUnion.java:287`
- `SelectUnion.getUnionType` — `org/h2/command/query/SelectUnion.java:83`
- `SelectUnion.getVisibleColumnCount` — `org/h2/command/query/SelectUnion.java:417`
- `SelectUnion.init` — `org/h2/command/query/SelectUnion.java:223`
- `SelectUnion.isConstantQuery` — `org/h2/command/query/SelectUnion.java:396`
- `SelectUnion.isEverything` — `org/h2/command/query/SelectUnion.java:374`
- `SelectUnion.isUnion` — `org/h2/command/query/SelectUnion.java:79`
- `SelectUnion.mapColumns` — `org/h2/command/query/SelectUnion.java:313`
- `SelectUnion.prepareExpressions` — `org/h2/command/query/SelectUnion.java:249`
- `SelectUnion.preparePlan` — `org/h2/command/query/SelectUnion.java:275`
- `SelectUnion.reset` — `org/h2/command/query/SelectUnion.java:459`
- `SelectUnion.setEvaluatable` — `org/h2/command/query/SelectUnion.java:319`
- `SelectUnion.setForUpdate` — `org/h2/command/query/SelectUnion.java:306`
- `SelectUnion.setSession` — `org/h2/command/query/SelectUnion.java:294`

### `TableValueConstructor` — `org/h2/command/query/TableValueConstructor.java:38`

- `TableValueConstructor.addGlobalCondition` — `org/h2/command/query/TableValueConstructor.java:285`
- `TableValueConstructor.allowGlobalConditions` — `org/h2/command/query/TableValueConstructor.java:290`
- `TableValueConstructor.findColumn` — `org/h2/command/query/TableValueConstructor.java:381`
- `TableValueConstructor.fireBeforeSelectTriggers` — `org/h2/command/query/TableValueConstructor.java:316`
- `TableValueConstructor.getColumns` — `org/h2/command/query/TableValueConstructor.java:376`
- `TableValueConstructor.getCost` — `org/h2/command/query/TableValueConstructor.java:248`
- `TableValueConstructor.getIfSingleRow` — `org/h2/command/query/TableValueConstructor.java:353`
- `TableValueConstructor.getPlanSQL` — `org/h2/command/query/TableValueConstructor.java:321`
- `TableValueConstructor.getTables` — `org/h2/command/query/TableValueConstructor.java:253`
- `TableValueConstructor.getValue` — `org/h2/command/query/TableValueConstructor.java:386`
- `TableValueConstructor.getValuesSQL` — `org/h2/command/query/TableValueConstructor.java:109`
- `TableValueConstructor.getVisibleResult` — `org/h2/command/query/TableValueConstructor.java:87`
- `TableValueConstructor.init` — `org/h2/command/query/TableValueConstructor.java:160`
- `TableValueConstructor.isConstantQuery` — `org/h2/command/query/TableValueConstructor.java:338`
- `TableValueConstructor.isEverything` — `org/h2/command/query/TableValueConstructor.java:295`
- `TableValueConstructor.isUnion` — `org/h2/command/query/TableValueConstructor.java:121`
- `TableValueConstructor.mapColumns` — `org/h2/command/query/TableValueConstructor.java:265`
- `TableValueConstructor.optimize` — `org/h2/command/query/TableValueConstructor.java:391`
- `TableValueConstructor.prepareExpressions` — `org/h2/command/query/TableValueConstructor.java:171`
- `TableValueConstructor.preparePlan` — `org/h2/command/query/TableValueConstructor.java:198`
- `TableValueConstructor.setEvaluatable` — `org/h2/command/query/TableValueConstructor.java:275`
- `TableValueConstructor.setForUpdate` — `org/h2/command/query/TableValueConstructor.java:260`
- `TableValueConstructor.toTable` — `org/h2/command/query/TableValueConstructor.java:329`
- `TableValueConstructor.updateAggregate` — `org/h2/command/query/TableValueConstructor.java:306`

## org.h2.compress

### `CompressDeflate` — `org/h2/compress/CompressDeflate.java:27`

- `CompressDeflate.compress` — `org/h2/compress/CompressDeflate.java:55`
- `CompressDeflate.expand` — `org/h2/compress/CompressDeflate.java:79`
- `CompressDeflate.getAlgorithm` — `org/h2/compress/CompressDeflate.java:74`
- `CompressDeflate.setOptions` — `org/h2/compress/CompressDeflate.java:33`

### `CompressLZF` — `org/h2/compress/CompressLZF.java:86`

- `CompressLZF.compress` — `org/h2/compress/CompressLZF.java:158`
- `CompressLZF.expand` — `org/h2/compress/CompressLZF.java:370`
- `CompressLZF.getAlgorithm` — `org/h2/compress/CompressLZF.java:469`
- `CompressLZF.setOptions` — `org/h2/compress/CompressLZF.java:116`

### `CompressNo` — `org/h2/compress/CompressNo.java:13`

- `CompressNo.compress` — `org/h2/compress/CompressNo.java:26`
- `CompressNo.expand` — `org/h2/compress/CompressNo.java:32`
- `CompressNo.getAlgorithm` — `org/h2/compress/CompressNo.java:16`
- `CompressNo.setOptions` — `org/h2/compress/CompressNo.java:21`

### `Compressor` — `org/h2/compress/Compressor.java:12`

- `Compressor.compress` — `org/h2/compress/Compressor.java:46`
- `Compressor.expand` — `org/h2/compress/Compressor.java:58`
- `Compressor.getAlgorithm` — `org/h2/compress/Compressor.java:34`
- `Compressor.setOptions` — `org/h2/compress/Compressor.java:67`

### `LZFInputStream` — `org/h2/compress/LZFInputStream.java:17`

- `LZFInputStream.close` — `org/h2/compress/LZFInputStream.java:129`
- `LZFInputStream.read` — `org/h2/compress/LZFInputStream.java:85`

### `LZFOutputStream` — `org/h2/compress/LZFOutputStream.java:16`

- `LZFOutputStream.close` — `org/h2/compress/LZFOutputStream.java:97`
- `LZFOutputStream.flush` — `org/h2/compress/LZFOutputStream.java:91`
- `LZFOutputStream.write` — `org/h2/compress/LZFOutputStream.java:47`

## org.h2.constraint

### `Constraint` — `org/h2/constraint/Constraint.java:24`

- `Constraint.checkExistingData` — `org/h2/constraint/Constraint.java:168`
- `Constraint.checkRow` — `org/h2/constraint/Constraint.java:114`
- `Constraint.compareTo` — `org/h2/constraint/Constraint.java:209`
- `Constraint.getConstraintType` — `org/h2/constraint/Constraint.java:103`
- `Constraint.getCreateSQLWithoutIndexes` — `org/h2/constraint/Constraint.java:153`
- `Constraint.getExpression` — `org/h2/constraint/Constraint.java:144`
- `Constraint.getIndex` — `org/h2/constraint/Constraint.java:182`
- `Constraint.getRefTable` — `org/h2/constraint/Constraint.java:204`
- `Constraint.getReferencedColumns` — `org/h2/constraint/Constraint.java:137`
- `Constraint.getReferencedConstraint` — `org/h2/constraint/Constraint.java:191`
- `Constraint.getSqlName` — `org/h2/constraint/Constraint.java:53`
- `Constraint.getTable` — `org/h2/constraint/Constraint.java:200`
- `Constraint.getType` — `org/h2/constraint/Constraint.java:196`
- `Constraint.isBefore` — `org/h2/constraint/Constraint.java:160`
- `Constraint.isCheck` — `org/h2/constraint/Constraint.java:69`
- `Constraint.isEverything` — `org/h2/constraint/Constraint.java:223`
- `Constraint.isUnique` — `org/h2/constraint/Constraint.java:79`
- `Constraint.rebuild` — `org/h2/constraint/Constraint.java:174`
- `Constraint.setIndexOwner` — `org/h2/constraint/Constraint.java:129`
- `Constraint.usesIndex` — `org/h2/constraint/Constraint.java:122`

### `ConstraintActionType` — `org/h2/constraint/ConstraintActionType.java:11`

- `ConstraintActionType.getSqlName` — `org/h2/constraint/ConstraintActionType.java:53`
- `ConstraintActionType.isNoActionOrRestrict` — `org/h2/constraint/ConstraintActionType.java:64`

### `ConstraintCheck` — `org/h2/constraint/ConstraintCheck.java:27`

- `ConstraintCheck.checkExistingData` — `org/h2/constraint/ConstraintCheck.java:139`
- `ConstraintCheck.checkRow` — `org/h2/constraint/ConstraintCheck.java:90`
- `ConstraintCheck.getConstraintType` — `org/h2/constraint/ConstraintCheck.java:37`
- `ConstraintCheck.getCreateSQL` — `org/h2/constraint/ConstraintCheck.java:75`
- `ConstraintCheck.getCreateSQLForCopy` — `org/h2/constraint/ConstraintCheck.java:50`
- `ConstraintCheck.getCreateSQLWithoutIndexes` — `org/h2/constraint/ConstraintCheck.java:70`
- `ConstraintCheck.getExpression` — `org/h2/constraint/ConstraintCheck.java:129`
- `ConstraintCheck.getReferencedColumns` — `org/h2/constraint/ConstraintCheck.java:122`
- `ConstraintCheck.isBefore` — `org/h2/constraint/ConstraintCheck.java:134`
- `ConstraintCheck.isEverything` — `org/h2/constraint/ConstraintCheck.java:160`
- `ConstraintCheck.rebuild` — `org/h2/constraint/ConstraintCheck.java:155`
- `ConstraintCheck.removeChildrenAndResources` — `org/h2/constraint/ConstraintCheck.java:80`
- `ConstraintCheck.setExpression` — `org/h2/constraint/ConstraintCheck.java:45`
- `ConstraintCheck.setIndexOwner` — `org/h2/constraint/ConstraintCheck.java:117`
- `ConstraintCheck.setTableFilter` — `org/h2/constraint/ConstraintCheck.java:41`
- `ConstraintCheck.usesIndex` — `org/h2/constraint/ConstraintCheck.java:112`

### `ConstraintDomain` — `org/h2/constraint/ConstraintDomain.java:33`

- `ConstraintDomain.check` — `org/h2/constraint/ConstraintDomain.java:119`
- `ConstraintDomain.checkExistingData` — `org/h2/constraint/ConstraintDomain.java:186`
- `ConstraintDomain.checkRow` — `org/h2/constraint/ConstraintDomain.java:107`
- `ConstraintDomain.getCheckConstraint` — `org/h2/constraint/ConstraintDomain.java:138`
- `ConstraintDomain.getConstraintType` — `org/h2/constraint/ConstraintDomain.java:48`
- `ConstraintDomain.getCreateSQL` — `org/h2/constraint/ConstraintDomain.java:84`
- `ConstraintDomain.getCreateSQLWithoutIndexes` — `org/h2/constraint/ConstraintDomain.java:79`
- `ConstraintDomain.getDomain` — `org/h2/constraint/ConstraintDomain.java:57`
- `ConstraintDomain.getExpression` — `org/h2/constraint/ConstraintDomain.java:176`
- `ConstraintDomain.getReferencedColumns` — `org/h2/constraint/ConstraintDomain.java:169`
- `ConstraintDomain.isBefore` — `org/h2/constraint/ConstraintDomain.java:181`
- `ConstraintDomain.isEverything` — `org/h2/constraint/ConstraintDomain.java:200`
- `ConstraintDomain.rebuild` — `org/h2/constraint/ConstraintDomain.java:195`
- `ConstraintDomain.removeChildrenAndResources` — `org/h2/constraint/ConstraintDomain.java:98`
- `ConstraintDomain.setExpression` — `org/h2/constraint/ConstraintDomain.java:67`
- `ConstraintDomain.setIndexOwner` — `org/h2/constraint/ConstraintDomain.java:164`
- `ConstraintDomain.usesIndex` — `org/h2/constraint/ConstraintDomain.java:159`

### `ConstraintReferential` — `org/h2/constraint/ConstraintReferential.java:33`

- `ConstraintReferential.checkExistingData` — `org/h2/constraint/ConstraintReferential.java:576`
- `ConstraintReferential.checkRow` — `org/h2/constraint/ConstraintReferential.java:240`
- `ConstraintReferential.getColumns` — `org/h2/constraint/ConstraintReferential.java:163`
- `ConstraintReferential.getConstraintType` — `org/h2/constraint/ConstraintReferential.java:51`
- `ConstraintReferential.getCreateSQL` — `org/h2/constraint/ConstraintReferential.java:155`
- `ConstraintReferential.getCreateSQLForCopy` — `org/h2/constraint/ConstraintReferential.java:64`
- `ConstraintReferential.getCreateSQLWithoutIndexes` — `org/h2/constraint/ConstraintReferential.java:150`
- `ConstraintReferential.getDeleteAction` — `org/h2/constraint/ConstraintReferential.java:430`
- `ConstraintReferential.getIndex` — `org/h2/constraint/ConstraintReferential.java:612`
- `ConstraintReferential.getRefColumns` — `org/h2/constraint/ConstraintReferential.java:186`
- `ConstraintReferential.getRefTable` — `org/h2/constraint/ConstraintReferential.java:552`
- `ConstraintReferential.getReferencedColumns` — `org/h2/constraint/ConstraintReferential.java:168`
- `ConstraintReferential.getReferencedConstraint` — `org/h2/constraint/ConstraintReferential.java:617`
- `ConstraintReferential.getUpdateAction` — `org/h2/constraint/ConstraintReferential.java:484`
- `ConstraintReferential.isBefore` — `org/h2/constraint/ConstraintReferential.java:571`
- `ConstraintReferential.rebuild` — `org/h2/constraint/ConstraintReferential.java:512`
- `ConstraintReferential.removeChildrenAndResources` — `org/h2/constraint/ConstraintReferential.java:221`
- `ConstraintReferential.setColumns` — `org/h2/constraint/ConstraintReferential.java:159`
- `ConstraintReferential.setDeleteAction` — `org/h2/constraint/ConstraintReferential.java:439`
- `ConstraintReferential.setIndex` — `org/h2/constraint/ConstraintReferential.java:204`
- `ConstraintReferential.setIndexOwner` — `org/h2/constraint/ConstraintReferential.java:562`
- `ConstraintReferential.setRefColumns` — `org/h2/constraint/ConstraintReferential.java:182`
- `ConstraintReferential.setRefConstraint` — `org/h2/constraint/ConstraintReferential.java:216`
- `ConstraintReferential.setRefTable` — `org/h2/constraint/ConstraintReferential.java:190`

### `ConstraintUnique` — `org/h2/constraint/ConstraintUnique.java:23`

- `ConstraintUnique.checkExistingData` — `org/h2/constraint/ConstraintUnique.java:148`
- `ConstraintUnique.checkRow` — `org/h2/constraint/ConstraintUnique.java:119`
- `ConstraintUnique.getColumns` — `org/h2/constraint/ConstraintUnique.java:92`
- `ConstraintUnique.getConstraintType` — `org/h2/constraint/ConstraintUnique.java:53`
- `ConstraintUnique.getCreateSQL` — `org/h2/constraint/ConstraintUnique.java:88`
- `ConstraintUnique.getCreateSQLForCopy` — `org/h2/constraint/ConstraintUnique.java:58`
- `ConstraintUnique.getCreateSQLWithoutIndexes` — `org/h2/constraint/ConstraintUnique.java:83`
- `ConstraintUnique.getIndex` — `org/h2/constraint/ConstraintUnique.java:154`
- `ConstraintUnique.getNullsDistinct` — `org/h2/constraint/ConstraintUnique.java:166`
- `ConstraintUnique.getReferencedColumns` — `org/h2/constraint/ConstraintUnique.java:134`
- `ConstraintUnique.isBefore` — `org/h2/constraint/ConstraintUnique.java:143`
- `ConstraintUnique.rebuild` — `org/h2/constraint/ConstraintUnique.java:159`
- `ConstraintUnique.removeChildrenAndResources` — `org/h2/constraint/ConstraintUnique.java:97`
- `ConstraintUnique.setIndexOwner` — `org/h2/constraint/ConstraintUnique.java:129`
- `ConstraintUnique.usesIndex` — `org/h2/constraint/ConstraintUnique.java:124`

### `DomainColumnResolver` — `org/h2/constraint/DomainColumnResolver.java:17`

- `DomainColumnResolver.findColumn` — `org/h2/constraint/DomainColumnResolver.java:42`
- `DomainColumnResolver.getColumnName` — `org/h2/constraint/DomainColumnResolver.java:59`
- `DomainColumnResolver.getColumns` — `org/h2/constraint/DomainColumnResolver.java:37`
- `DomainColumnResolver.getValue` — `org/h2/constraint/DomainColumnResolver.java:32`
- `DomainColumnResolver.getValueType` — `org/h2/constraint/DomainColumnResolver.java:68`
- `DomainColumnResolver.setValue` — `org/h2/constraint/DomainColumnResolver.java:27`

## org.h2.engine

### `CastDataProvider` — `org/h2/engine/CastDataProvider.java:15`

- `CastDataProvider.currentTimeZone` — `org/h2/engine/CastDataProvider.java:30`
- `CastDataProvider.currentTimestamp` — `org/h2/engine/CastDataProvider.java:23`
- `CastDataProvider.getJavaObjectSerializer` — `org/h2/engine/CastDataProvider.java:44`
- `CastDataProvider.getMode` — `org/h2/engine/CastDataProvider.java:37`
- `CastDataProvider.zeroBasedEnums` — `org/h2/engine/CastDataProvider.java:51`

### `Comment` — `org/h2/engine/Comment.java:15`

- `Comment.checkRename` — `org/h2/engine/Comment.java:82`
- `Comment.getCreateSQL` — `org/h2/engine/Comment.java:59`
- `Comment.getType` — `org/h2/engine/Comment.java:72`
- `Comment.removeChildrenAndResources` — `org/h2/engine/Comment.java:77`
- `Comment.setCommentText` — `org/h2/engine/Comment.java:104`

### `ConnectionInfo` — `org/h2/engine/ConnectionInfo.java:33`

- `ConnectionInfo.cleanAuthenticationInfo` — `org/h2/engine/ConnectionInfo.java:796`
- `ConnectionInfo.clone` — `org/h2/engine/ConnectionInfo.java:191`
- `ConnectionInfo.getDbSettings` — `org/h2/engine/ConnectionInfo.java:752`
- `ConnectionInfo.getFilePasswordHash` — `org/h2/engine/ConnectionInfo.java:486`
- `ConnectionInfo.getName` — `org/h2/engine/ConnectionInfo.java:456`
- `ConnectionInfo.getNetworkConnectionInfo` — `org/h2/engine/ConnectionInfo.java:739`
- `ConnectionInfo.getOriginalURL` — `org/h2/engine/ConnectionInfo.java:663`
- `ConnectionInfo.getProperty` — `org/h2/engine/ConnectionInfo.java:421`
- `ConnectionInfo.getTimeZone` — `org/h2/engine/ConnectionInfo.java:710`
- `ConnectionInfo.getURL` — `org/h2/engine/ConnectionInfo.java:654`
- `ConnectionInfo.getUserName` — `org/h2/engine/ConnectionInfo.java:499`
- `ConnectionInfo.hidePasswords` — `org/h2/engine/ConnectionInfo.java:686`
- `ConnectionInfo.isIgnoredByParser` — `org/h2/engine/ConnectionInfo.java:186`
- `ConnectionInfo.isPersistent` — `org/h2/engine/ConnectionInfo.java:285`
- `ConnectionInfo.isRemote` — `org/h2/engine/ConnectionInfo.java:276`
- `ConnectionInfo.removeProperty` — `org/h2/engine/ConnectionInfo.java:432`
- `ConnectionInfo.setBaseDir` — `org/h2/engine/ConnectionInfo.java:233`
- `ConnectionInfo.setFileEncryptionKey` — `org/h2/engine/ConnectionInfo.java:632`
- `ConnectionInfo.setFilePasswordHash` — `org/h2/engine/ConnectionInfo.java:628`
- `ConnectionInfo.setNetworkConnectionInfo` — `org/h2/engine/ConnectionInfo.java:748`
- `ConnectionInfo.setOriginalURL` — `org/h2/engine/ConnectionInfo.java:672`
- `ConnectionInfo.setProperty` — `org/h2/engine/ConnectionInfo.java:642`
- `ConnectionInfo.setServerKey` — `org/h2/engine/ConnectionInfo.java:728`
- `ConnectionInfo.setUserName` — `org/h2/engine/ConnectionInfo.java:610`

### `Constants` — `org/h2/engine/Constants.java:13`


### `Database` — `org/h2/engine/Database.java:98`

- `Database.addDatabaseObject` — `org/h2/engine/Database.java:950`
- `Database.addSchemaObject` — `org/h2/engine/Database.java:925`
- `Database.allocateObjectId` — `org/h2/engine/Database.java:1371`
- `Database.checkPowerOff` — `org/h2/engine/Database.java:477`
- `Database.checkWritingAllowed` — `org/h2/engine/Database.java:1826`
- `Database.checkpoint` — `org/h2/engine/Database.java:2322`
- `Database.currentTimeZone` — `org/h2/engine/Database.java:2554`
- `Database.currentTimestamp` — `org/h2/engine/Database.java:2545`
- `Database.equalsIdentifiers` — `org/h2/engine/Database.java:2411`
- `Database.exceptionThrown` — `org/h2/engine/Database.java:1975`
- `Database.findComment` — `org/h2/engine/Database.java:979`
- `Database.findRole` — `org/h2/engine/Database.java:993`
- `Database.findSchema` — `org/h2/engine/Database.java:1004`
- `Database.findSetting` — `org/h2/engine/Database.java:1017`
- `Database.findUser` — `org/h2/engine/Database.java:1027`
- `Database.findUserOrRole` — `org/h2/engine/Database.java:1054`
- `Database.flush` — `org/h2/engine/Database.java:1914`
- `Database.getAllComments` — `org/h2/engine/Database.java:1398`
- `Database.getAllRights` — `org/h2/engine/Database.java:1409`
- `Database.getAllSchemas` — `org/h2/engine/Database.java:1439`
- `Database.getAllSchemasNoMeta` — `org/h2/engine/Database.java:1443`
- `Database.getAllSettings` — `org/h2/engine/Database.java:1447`
- `Database.getAllSynonyms` — `org/h2/engine/Database.java:1431`
- `Database.getAllTablesAndViews` — `org/h2/engine/Database.java:1418`

### `DbObject` — `org/h2/engine/DbObject.java:20`

- `DbObject.checkRename` — `org/h2/engine/DbObject.java:277`
- `DbObject.equals` — `org/h2/engine/DbObject.java:329`
- `DbObject.getChildren` — `org/h2/engine/DbObject.java:173`
- `DbObject.getComment` — `org/h2/engine/DbObject.java:324`
- `DbObject.getCreateSQL` — `org/h2/engine/DbObject.java:249`
- `DbObject.getCreateSQLForCopy` — `org/h2/engine/DbObject.java:231`
- `DbObject.getCreateSQLForMeta` — `org/h2/engine/DbObject.java:240`
- `DbObject.getDatabase` — `org/h2/engine/DbObject.java:182`
- `DbObject.getDropSQL` — `org/h2/engine/DbObject.java:256`
- `DbObject.getId` — `org/h2/engine/DbObject.java:191`
- `DbObject.getModificationId` — `org/h2/engine/DbObject.java:149`
- `DbObject.getName` — `org/h2/engine/DbObject.java:200`
- `DbObject.getSQL` — `org/h2/engine/DbObject.java:158`
- `DbObject.getType` — `org/h2/engine/DbObject.java:265`
- `DbObject.hashCode` — `org/h2/engine/DbObject.java:336`
- `DbObject.isTemporary` — `org/h2/engine/DbObject.java:297`
- `DbObject.isValid` — `org/h2/engine/DbObject.java:219`
- `DbObject.removeChildrenAndResources` — `org/h2/engine/DbObject.java:272`
- `DbObject.rename` — `org/h2/engine/DbObject.java:286`
- `DbObject.setComment` — `org/h2/engine/DbObject.java:315`
- `DbObject.setModified` — `org/h2/engine/DbObject.java:145`
- `DbObject.setTemporary` — `org/h2/engine/DbObject.java:306`
- `DbObject.toString` — `org/h2/engine/DbObject.java:341`

### `DbSettings` — `org/h2/engine/DbSettings.java:25`


### `Engine` — `org/h2/engine/Engine.java:33`

- `Engine.createSession` — `org/h2/engine/Engine.java:229`
- `Engine.isOpen` — `org/h2/engine/Engine.java:54`

### `GeneratedKeysMode` — `org/h2/engine/GeneratedKeysMode.java:13`

- `GeneratedKeysMode.valueOf` — `org/h2/engine/GeneratedKeysMode.java:46`

### `IsolationLevel` — `org/h2/engine/IsolationLevel.java:15`

- `IsolationLevel.allowNonRepeatableRead` — `org/h2/engine/IsolationLevel.java:158`
- `IsolationLevel.fromJdbc` — `org/h2/engine/IsolationLevel.java:54`
- `IsolationLevel.fromLockMode` — `org/h2/engine/IsolationLevel.java:79`
- `IsolationLevel.fromSql` — `org/h2/engine/IsolationLevel.java:99`
- `IsolationLevel.getJdbc` — `org/h2/engine/IsolationLevel.java:140`
- `IsolationLevel.getLockMode` — `org/h2/engine/IsolationLevel.java:149`
- `IsolationLevel.getSQL` — `org/h2/engine/IsolationLevel.java:131`

### `MetaRecord` — `org/h2/engine/MetaRecord.java:24`

- `MetaRecord.compareTo` — `org/h2/engine/MetaRecord.java:155`
- `MetaRecord.getId` — `org/h2/engine/MetaRecord.java:136`
- `MetaRecord.getObjectType` — `org/h2/engine/MetaRecord.java:140`
- `MetaRecord.getSQL` — `org/h2/engine/MetaRecord.java:144`
- `MetaRecord.populateRowFromDBObject` — `org/h2/engine/MetaRecord.java:51`
- `MetaRecord.toString` — `org/h2/engine/MetaRecord.java:210`

### `Mode` — `org/h2/engine/Mode.java:21`

- `Mode.getEnum` — `org/h2/engine/Mode.java:766`
- `Mode.getInstance` — `org/h2/engine/Mode.java:754`
- `Mode.getName` — `org/h2/engine/Mode.java:762`
- `Mode.getRegular` — `org/h2/engine/Mode.java:758`
- `Mode.toString` — `org/h2/engine/Mode.java:771`

### `NullsDistinct` — `org/h2/engine/NullsDistinct.java:14`

- `NullsDistinct.getSQL` — `org/h2/engine/NullsDistinct.java:32`

### `Procedure` — `org/h2/engine/Procedure.java:14`

- `Procedure.getName` — `org/h2/engine/Procedure.java:24`
- `Procedure.getPrepared` — `org/h2/engine/Procedure.java:28`

### `QueryStatisticsData` — `org/h2/engine/QueryStatisticsData.java:19`

- `QueryStatisticsData.getExecutionTimeStandardDeviation` — `org/h2/engine/QueryStatisticsData.java:169`
- `QueryStatisticsData.getQueries` — `org/h2/engine/QueryStatisticsData.java:36`
- `QueryStatisticsData.getRowCountStandardDeviation` — `org/h2/engine/QueryStatisticsData.java:174`
- `QueryStatisticsData.setMaxQueryEntries` — `org/h2/engine/QueryStatisticsData.java:32`
- `QueryStatisticsData.update` — `org/h2/engine/QueryStatisticsData.java:53`

### `Right` — `org/h2/engine/Right.java:17`

- `Right.checkRename` — `org/h2/engine/Right.java:179`
- `Right.getCreateSQL` — `org/h2/engine/Right.java:155`
- `Right.getCreateSQLForCopy` — `org/h2/engine/Right.java:128`
- `Right.getGrantedObject` — `org/h2/engine/Right.java:119`
- `Right.getGrantedRole` — `org/h2/engine/Right.java:115`
- `Right.getGrantee` — `org/h2/engine/Right.java:123`
- `Right.getRightMask` — `org/h2/engine/Right.java:187`
- `Right.getRights` — `org/h2/engine/Right.java:100`
- `Right.getType` — `org/h2/engine/Right.java:160`
- `Right.removeChildrenAndResources` — `org/h2/engine/Right.java:165`
- `Right.setRightMask` — `org/h2/engine/Right.java:183`

### `RightOwner` — `org/h2/engine/RightOwner.java:26`

- `RightOwner.checkOwnsNoSchemas` — `org/h2/engine/RightOwner.java:286`
- `RightOwner.getRightForObject` — `org/h2/engine/RightOwner.java:259`
- `RightOwner.getRightForRole` — `org/h2/engine/RightOwner.java:272`
- `RightOwner.grantRight` — `org/h2/engine/RightOwner.java:179`
- `RightOwner.grantRole` — `org/h2/engine/RightOwner.java:207`
- `RightOwner.isRoleGranted` — `org/h2/engine/RightOwner.java:53`
- `RightOwner.isTableRightGranted` — `org/h2/engine/RightOwner.java:122`
- `RightOwner.rename` — `org/h2/engine/RightOwner.java:43`
- `RightOwner.revokeTemporaryRightsOnRoles` — `org/h2/engine/RightOwner.java:236`

### `Role` — `org/h2/engine/Role.java:16`

- `Role.getChildren` — `org/h2/engine/Role.java:53`
- `Role.getCreateSQL` — `org/h2/engine/Role.java:31`
- `Role.getType` — `org/h2/engine/Role.java:48`
- `Role.removeChildrenAndResources` — `org/h2/engine/Role.java:64`

### `Session` — `org/h2/engine/Session.java:22`

- `Session.addTemporaryLob` — `org/h2/engine/Session.java:211`
- `Session.cancel` — `org/h2/engine/Session.java:188`
- `Session.close` — `org/h2/engine/Session.java:155`
- `Session.getAutoCommit` — `org/h2/engine/Session.java:195`
- `Session.getClusterServers` — `org/h2/engine/Session.java:141`
- `Session.getCurrentSchemaName` — `org/h2/engine/Session.java:232`
- `Session.getDataHandler` — `org/h2/engine/Session.java:176`
- `Session.getDatabaseMeta` — `org/h2/engine/Session.java:276`
- `Session.getDynamicSettings` — `org/h2/engine/Session.java:269`
- `Session.getIsolationLevel` — `org/h2/engine/Session.java:246`
- `Session.getStaticSettings` — `org/h2/engine/Session.java:261`
- `Session.getTrace` — `org/h2/engine/Session.java:162`
- `Session.hasPendingTransaction` — `org/h2/engine/Session.java:183`
- `Session.isClosed` — `org/h2/engine/Session.java:169`
- `Session.isLockedByCurrentThread` — `org/h2/engine/Session.java:131`
- `Session.isOldInformationSchema` — `org/h2/engine/Session.java:283`
- `Session.isRemote` — `org/h2/engine/Session.java:218`
- `Session.lock` — `org/h2/engine/Session.java:112`
- `Session.prepareCommand` — `org/h2/engine/Session.java:149`
- `Session.resetThreadLocalSession` — `org/h2/engine/Session.java:301`
- `Session.setAutoCommit` — `org/h2/engine/Session.java:203`
- `Session.setCurrentSchemaName` — `org/h2/engine/Session.java:225`
- `Session.setIsolationLevel` — `org/h2/engine/Session.java:253`
- `Session.setNetworkConnectionInfo` — `org/h2/engine/Session.java:239`

### `SessionLocal` — `org/h2/engine/SessionLocal.java:77`

- `SessionLocal.addLocalTempTable` — `org/h2/engine/SessionLocal.java:426`
- `SessionLocal.addLocalTempTableConstraint` — `org/h2/engine/SessionLocal.java:539`
- `SessionLocal.addLocalTempTableIndex` — `org/h2/engine/SessionLocal.java:483`
- `SessionLocal.addProcedure` — `org/h2/engine/SessionLocal.java:1453`
- `SessionLocal.addSavepoint` — `org/h2/engine/SessionLocal.java:1169`
- `SessionLocal.addTemporaryLob` — `org/h2/engine/SessionLocal.java:1797`
- `SessionLocal.areEqual` — `org/h2/engine/SessionLocal.java:2026`
- `SessionLocal.begin` — `org/h2/engine/SessionLocal.java:1507`
- `SessionLocal.cancel` — `org/h2/engine/SessionLocal.java:925`
- `SessionLocal.checkAdminFunction` — `org/h2/engine/SessionLocal.java:325`
- `SessionLocal.checkCanceled` — `org/h2/engine/SessionLocal.java:1330`
- `SessionLocal.clearViewIndexCache` — `org/h2/engine/SessionLocal.java:1792`
- `SessionLocal.close` — `org/h2/engine/SessionLocal.java:940`
- `SessionLocal.commit` — `org/h2/engine/SessionLocal.java:716`
- `SessionLocal.compare` — `org/h2/engine/SessionLocal.java:2041`
- `SessionLocal.compareTypeSafe` — `org/h2/engine/SessionLocal.java:2069`
- `SessionLocal.compareWithNull` — `org/h2/engine/SessionLocal.java:2056`
- `SessionLocal.createConnection` — `org/h2/engine/SessionLocal.java:1393`
- `SessionLocal.currentTimeZone` — `org/h2/engine/SessionLocal.java:1994`
- `SessionLocal.currentTimestamp` — `org/h2/engine/SessionLocal.java:1930`
- `SessionLocal.endStatement` — `org/h2/engine/SessionLocal.java:1769`
- `SessionLocal.equals` — `org/h2/engine/SessionLocal.java:98`
- `SessionLocal.findLocalTempTable` — `org/h2/engine/SessionLocal.java:406`
- `SessionLocal.findLocalTempTableConstraint` — `org/h2/engine/SessionLocal.java:513`

### `SessionRemote` — `org/h2/engine/SessionRemote.java:54`

- `SessionRemote.addTemporaryLob` — `org/h2/engine/SessionRemote.java:819`
- `SessionRemote.autoCommitIfCluster` — `org/h2/engine/SessionRemote.java:296`
- `SessionRemote.cancel` — `org/h2/engine/SessionRemote.java:197`
- `SessionRemote.cancelStatement` — `org/h2/engine/SessionRemote.java:208`
- `SessionRemote.checkClosed` — `org/h2/engine/SessionRemote.java:558`
- `SessionRemote.checkPowerOff` — `org/h2/engine/SessionRemote.java:704`
- `SessionRemote.checkWritingAllowed` — `org/h2/engine/SessionRemote.java:709`
- `SessionRemote.close` — `org/h2/engine/SessionRemote.java:565`
- `SessionRemote.connectEmbeddedOrServer` — `org/h2/engine/SessionRemote.java:334`
- `SessionRemote.currentTimeZone` — `org/h2/engine/SessionRemote.java:1005`
- `SessionRemote.currentTimestamp` — `org/h2/engine/SessionRemote.java:1000`
- `SessionRemote.done` — `org/h2/engine/SessionRemote.java:621`
- `SessionRemote.getAutoCommit` — `org/h2/engine/SessionRemote.java:250`
- `SessionRemote.getClientVersion` — `org/h2/engine/SessionRemote.java:245`
- `SessionRemote.getClusterServers` — `org/h2/engine/SessionRemote.java:125`
- `SessionRemote.getCompareMode` — `org/h2/engine/SessionRemote.java:825`
- `SessionRemote.getCurrentId` — `org/h2/engine/SessionRemote.java:607`
- `SessionRemote.getCurrentSchemaName` — `org/h2/engine/SessionRemote.java:835`
- `SessionRemote.getDataHandler` — `org/h2/engine/SessionRemote.java:745`
- `SessionRemote.getDatabaseMeta` — `org/h2/engine/SessionRemote.java:1015`
- `SessionRemote.getDatabasePath` — `org/h2/engine/SessionRemote.java:714`
- `SessionRemote.getDynamicSettings` — `org/h2/engine/SessionRemote.java:943`
- `SessionRemote.getIsolationLevel` — `org/h2/engine/SessionRemote.java:873`
- `SessionRemote.getJavaObjectSerializer` — `org/h2/engine/SessionRemote.java:811`

### `Setting` — `org/h2/engine/Setting.java:14`

- `Setting.checkRename` — `org/h2/engine/Setting.java:73`
- `Setting.getCreateSQL` — `org/h2/engine/Setting.java:50`
- `Setting.getIntValue` — `org/h2/engine/Setting.java:37`
- `Setting.getSQL` — `org/h2/engine/Setting.java:24`
- `Setting.getStringValue` — `org/h2/engine/Setting.java:45`
- `Setting.getType` — `org/h2/engine/Setting.java:62`
- `Setting.removeChildrenAndResources` — `org/h2/engine/Setting.java:67`
- `Setting.setIntValue` — `org/h2/engine/Setting.java:33`
- `Setting.setStringValue` — `org/h2/engine/Setting.java:41`

### `SettingsBase` — `org/h2/engine/SettingsBase.java:21`

- `SettingsBase.getSettings` — `org/h2/engine/SettingsBase.java:118`
- `SettingsBase.getSortedSettings` — `org/h2/engine/SettingsBase.java:127`

### `SysProperties` — `org/h2/engine/SysProperties.java:32`

- `SysProperties.getBaseDir` — `org/h2/engine/SysProperties.java:408`
- `SysProperties.getScriptDirectory` — `org/h2/engine/SysProperties.java:420`
- `SysProperties.setBaseDir` — `org/h2/engine/SysProperties.java:397`

### `User` — `org/h2/engine/User.java:24`

- `User.checkAdmin` — `org/h2/engine/User.java:129`
- `User.checkSchemaAdmin` — `org/h2/engine/User.java:141`
- `User.checkSchemaOwner` — `org/h2/engine/User.java:154`
- `User.checkTableRight` — `org/h2/engine/User.java:184`
- `User.getChildren` — `org/h2/engine/User.java:213`
- `User.getCreateSQL` — `org/h2/engine/User.java:73`
- `User.getType` — `org/h2/engine/User.java:208`
- `User.hasTableRight` — `org/h2/engine/User.java:197`
- `User.isAdmin` — `org/h2/engine/User.java:40`
- `User.removeChildrenAndResources` — `org/h2/engine/User.java:229`
- `User.setAdmin` — `org/h2/engine/User.java:36`
- `User.setSaltAndHash` — `org/h2/engine/User.java:50`
- `User.setUserPasswordHash` — `org/h2/engine/User.java:61`

### `UserBuilder` — `org/h2/engine/UserBuilder.java:10`

- `UserBuilder.buildUser` — `org/h2/engine/UserBuilder.java:24`

## org.h2.expression

### `Alias` — `org/h2/expression/Alias.java:18`

- `Alias.getAlias` — `org/h2/expression/Alias.java:78`
- `Alias.getColumnName` — `org/h2/expression/Alias.java:119`
- `Alias.getColumnNameForView` — `org/h2/expression/Alias.java:83`
- `Alias.getCost` — `org/h2/expression/Alias.java:98`
- `Alias.getNonAliasExpression` — `org/h2/expression/Alias.java:31`
- `Alias.getNullable` — `org/h2/expression/Alias.java:88`
- `Alias.getSchemaName` — `org/h2/expression/Alias.java:103`
- `Alias.getTableName` — `org/h2/expression/Alias.java:111`
- `Alias.getType` — `org/h2/expression/Alias.java:41`
- `Alias.getUnenclosedSQL` — `org/h2/expression/Alias.java:67`
- `Alias.getValue` — `org/h2/expression/Alias.java:36`
- `Alias.isEverything` — `org/h2/expression/Alias.java:93`
- `Alias.isIdentity` — `org/h2/expression/Alias.java:62`
- `Alias.mapColumns` — `org/h2/expression/Alias.java:46`
- `Alias.optimize` — `org/h2/expression/Alias.java:51`
- `Alias.setEvaluatable` — `org/h2/expression/Alias.java:57`
- `Alias.updateAggregate` — `org/h2/expression/Alias.java:73`

### `ArrayConstructorByQuery` — `org/h2/expression/ArrayConstructorByQuery.java:25`

- `ArrayConstructorByQuery.getCost` — `org/h2/expression/ArrayConstructorByQuery.java:98`
- `ArrayConstructorByQuery.getType` — `org/h2/expression/ArrayConstructorByQuery.java:62`
- `ArrayConstructorByQuery.getUnenclosedSQL` — `org/h2/expression/ArrayConstructorByQuery.java:45`
- `ArrayConstructorByQuery.getValue` — `org/h2/expression/ArrayConstructorByQuery.java:50`
- `ArrayConstructorByQuery.isEverything` — `org/h2/expression/ArrayConstructorByQuery.java:93`
- `ArrayConstructorByQuery.mapColumns` — `org/h2/expression/ArrayConstructorByQuery.java:67`
- `ArrayConstructorByQuery.optimize` — `org/h2/expression/ArrayConstructorByQuery.java:72`
- `ArrayConstructorByQuery.setEvaluatable` — `org/h2/expression/ArrayConstructorByQuery.java:83`
- `ArrayConstructorByQuery.updateAggregate` — `org/h2/expression/ArrayConstructorByQuery.java:88`

### `ArrayElementReference` — `org/h2/expression/ArrayElementReference.java:23`

- `ArrayElementReference.getUnenclosedSQL` — `org/h2/expression/ArrayElementReference.java:30`
- `ArrayElementReference.getValue` — `org/h2/expression/ArrayElementReference.java:36`
- `ArrayElementReference.optimize` — `org/h2/expression/ArrayElementReference.java:62`

### `BinaryOperation` — `org/h2/expression/BinaryOperation.java:23`

- `BinaryOperation.getOperationType` — `org/h2/expression/BinaryOperation.java:450`
- `BinaryOperation.getUnenclosedSQL` — `org/h2/expression/BinaryOperation.java:74`
- `BinaryOperation.getValue` — `org/h2/expression/BinaryOperation.java:97`
- `BinaryOperation.needParentheses` — `org/h2/expression/BinaryOperation.java:69`
- `BinaryOperation.optimize` — `org/h2/expression/BinaryOperation.java:130`
- `BinaryOperation.setForcedType` — `org/h2/expression/BinaryOperation.java:61`

### `CompatibilityDatePlusTimeOperation` — `org/h2/expression/CompatibilityDatePlusTimeOperation.java:25`

- `CompatibilityDatePlusTimeOperation.getUnenclosedSQL` — `org/h2/expression/CompatibilityDatePlusTimeOperation.java:62`
- `CompatibilityDatePlusTimeOperation.getValue` — `org/h2/expression/CompatibilityDatePlusTimeOperation.java:68`
- `CompatibilityDatePlusTimeOperation.needParentheses` — `org/h2/expression/CompatibilityDatePlusTimeOperation.java:57`
- `CompatibilityDatePlusTimeOperation.optimize` — `org/h2/expression/CompatibilityDatePlusTimeOperation.java:108`

### `ConcatenationOperation` — `org/h2/expression/ConcatenationOperation.java:26`

- `ConcatenationOperation.getUnenclosedSQL` — `org/h2/expression/ConcatenationOperation.java:43`
- `ConcatenationOperation.getValue` — `org/h2/expression/ConcatenationOperation.java:54`
- `ConcatenationOperation.needParentheses` — `org/h2/expression/ConcatenationOperation.java:38`
- `ConcatenationOperation.optimize` — `org/h2/expression/ConcatenationOperation.java:140`

### `DomainValueExpression` — `org/h2/expression/DomainValueExpression.java:20`

- `DomainValueExpression.getCost` — `org/h2/expression/DomainValueExpression.java:74`
- `DomainValueExpression.getType` — `org/h2/expression/DomainValueExpression.java:33`
- `DomainValueExpression.getUnenclosedSQL` — `org/h2/expression/DomainValueExpression.java:58`
- `DomainValueExpression.getValue` — `org/h2/expression/DomainValueExpression.java:28`
- `DomainValueExpression.isEverything` — `org/h2/expression/DomainValueExpression.java:69`
- `DomainValueExpression.isValueSet` — `org/h2/expression/DomainValueExpression.java:53`
- `DomainValueExpression.mapColumns` — `org/h2/expression/DomainValueExpression.java:38`
- `DomainValueExpression.optimize` — `org/h2/expression/DomainValueExpression.java:45`

### `Expression` — `org/h2/expression/Expression.java:28`

- `Expression.addFilterConditions` — `org/h2/expression/Expression.java:477`
- `Expression.createIndexConditions` — `org/h2/expression/Expression.java:354`
- `Expression.getAlias` — `org/h2/expression/Expression.java:414`
- `Expression.getBooleanValue` — `org/h2/expression/Expression.java:343`
- `Expression.getColumnName` — `org/h2/expression/Expression.java:365`
- `Expression.getColumnNameForView` — `org/h2/expression/Expression.java:445`
- `Expression.getCost` — `org/h2/expression/Expression.java:273`
- `Expression.getEnclosedSQL` — `org/h2/expression/Expression.java:228`
- `Expression.getNonAliasExpression` — `org/h2/expression/Expression.java:468`
- `Expression.getNotIfPossible` — `org/h2/expression/Expression.java:283`
- `Expression.getNullable` — `org/h2/expression/Expression.java:392`
- `Expression.getSQL` — `org/h2/expression/Expression.java:166`
- `Expression.getSchemaName` — `org/h2/expression/Expression.java:374`
- `Expression.getSubexpression` — `org/h2/expression/Expression.java:510`
- `Expression.getSubexpressionCount` — `org/h2/expression/Expression.java:499`
- `Expression.getTableAlias` — `org/h2/expression/Expression.java:402`
- `Expression.getTableName` — `org/h2/expression/Expression.java:383`
- `Expression.getType` — `org/h2/expression/Expression.java:122`
- `Expression.getTypeIfStaticallyKnown` — `org/h2/expression/Expression.java:295`
- `Expression.getUnenclosedSQL` — `org/h2/expression/Expression.java:243`
- `Expression.getValue` — `org/h2/expression/Expression.java:113`
- `Expression.getWhenSQL` — `org/h2/expression/Expression.java:536`
- `Expression.getWhenValue` — `org/h2/expression/Expression.java:523`
- `Expression.isConstant` — `org/h2/expression/Expression.java:304`

### `ExpressionColumn` — `org/h2/expression/ExpressionColumn.java:44`

- `ExpressionColumn.createIndexConditions` — `org/h2/expression/ExpressionColumn.java:526`
- `ExpressionColumn.getAlias` — `org/h2/expression/ExpressionColumn.java:431`
- `ExpressionColumn.getColumn` — `org/h2/expression/ExpressionColumn.java:395`
- `ExpressionColumn.getColumnException` — `org/h2/expression/ExpressionColumn.java:324`
- `ExpressionColumn.getColumnName` — `org/h2/expression/ExpressionColumn.java:408`
- `ExpressionColumn.getColumnNameForView` — `org/h2/expression/ExpressionColumn.java:445`
- `ExpressionColumn.getCost` — `org/h2/expression/ExpressionColumn.java:521`
- `ExpressionColumn.getNotIfPossible` — `org/h2/expression/ExpressionColumn.java:534`
- `ExpressionColumn.getNullable` — `org/h2/expression/ExpressionColumn.java:455`
- `ExpressionColumn.getOriginalColumnName` — `org/h2/expression/ExpressionColumn.java:399`
- `ExpressionColumn.getOriginalTableAliasName` — `org/h2/expression/ExpressionColumn.java:403`
- `ExpressionColumn.getSchemaName` — `org/h2/expression/ExpressionColumn.java:419`
- `ExpressionColumn.getTableFilter` — `org/h2/expression/ExpressionColumn.java:183`
- `ExpressionColumn.getTableName` — `org/h2/expression/ExpressionColumn.java:425`
- `ExpressionColumn.getType` — `org/h2/expression/ExpressionColumn.java:387`
- `ExpressionColumn.getUnenclosedSQL` — `org/h2/expression/ExpressionColumn.java:142`
- `ExpressionColumn.getValue` — `org/h2/expression/ExpressionColumn.java:361`
- `ExpressionColumn.isEverything` — `org/h2/expression/ExpressionColumn.java:460`
- `ExpressionColumn.isIdentity` — `org/h2/expression/ExpressionColumn.java:450`
- `ExpressionColumn.mapColumns` — `org/h2/expression/ExpressionColumn.java:208`
- `ExpressionColumn.optimize` — `org/h2/expression/ExpressionColumn.java:292`
- `ExpressionColumn.setEvaluatable` — `org/h2/expression/ExpressionColumn.java:392`
- `ExpressionColumn.updateAggregate` — `org/h2/expression/ExpressionColumn.java:337`

### `ExpressionList` — `org/h2/expression/ExpressionList.java:22`

- `ExpressionList.cloneWithOrder` — `org/h2/expression/ExpressionList.java:162`
- `ExpressionList.getCost` — `org/h2/expression/ExpressionList.java:109`
- `ExpressionList.getSubexpression` — `org/h2/expression/ExpressionList.java:148`
- `ExpressionList.getSubexpressionCount` — `org/h2/expression/ExpressionList.java:143`
- `ExpressionList.getType` — `org/h2/expression/ExpressionList.java:43`
- `ExpressionList.getTypeIfStaticallyKnown` — `org/h2/expression/ExpressionList.java:118`
- `ExpressionList.getUnenclosedSQL` — `org/h2/expression/ExpressionList.java:85`
- `ExpressionList.getValue` — `org/h2/expression/ExpressionList.java:34`
- `ExpressionList.isArray` — `org/h2/expression/ExpressionList.java:152`
- `ExpressionList.isConstant` — `org/h2/expression/ExpressionList.java:133`
- `ExpressionList.isEverything` — `org/h2/expression/ExpressionList.java:99`
- `ExpressionList.mapColumns` — `org/h2/expression/ExpressionList.java:48`
- `ExpressionList.optimize` — `org/h2/expression/ExpressionList.java:55`
- `ExpressionList.setEvaluatable` — `org/h2/expression/ExpressionList.java:78`
- `ExpressionList.updateAggregate` — `org/h2/expression/ExpressionList.java:92`

### `ExpressionVisitor` — `org/h2/expression/ExpressionVisitor.java:20`

- `ExpressionVisitor.addDataModificationId` — `org/h2/expression/ExpressionVisitor.java:361`
- `ExpressionVisitor.addDependency` — `org/h2/expression/ExpressionVisitor.java:277`
- `ExpressionVisitor.allColumnsForTableFilters` — `org/h2/expression/ExpressionVisitor.java:408`
- `ExpressionVisitor.getColumnResolvers` — `org/h2/expression/ExpressionVisitor.java:350`
- `ExpressionVisitor.getColumnsVisitor` — `org/h2/expression/ExpressionVisitor.java:234`
- `ExpressionVisitor.getDecrementQueryLevelVisitor` — `org/h2/expression/ExpressionVisitor.java:265`
- `ExpressionVisitor.getDependencies` — `org/h2/expression/ExpressionVisitor.java:311`
- `ExpressionVisitor.getDependenciesVisitor` — `org/h2/expression/ExpressionVisitor.java:199`
- `ExpressionVisitor.getMaxDataModificationId` — `org/h2/expression/ExpressionVisitor.java:374`
- `ExpressionVisitor.getMaxModificationIdVisitor` — `org/h2/expression/ExpressionVisitor.java:249`
- `ExpressionVisitor.getNotFromResolverVisitor` — `org/h2/expression/ExpressionVisitor.java:223`
- `ExpressionVisitor.getOptimizableVisitor` — `org/h2/expression/ExpressionVisitor.java:211`
- `ExpressionVisitor.getResolver` — `org/h2/expression/ExpressionVisitor.java:339`
- `ExpressionVisitor.getTable` — `org/h2/expression/ExpressionVisitor.java:389`
- `ExpressionVisitor.getType` — `org/h2/expression/ExpressionVisitor.java:398`
- `ExpressionVisitor.incrementQueryLevel` — `org/h2/expression/ExpressionVisitor.java:321`

### `ExpressionWithFlags` — `org/h2/expression/ExpressionWithFlags.java:11`

- `ExpressionWithFlags.getFlags` — `org/h2/expression/ExpressionWithFlags.java:26`
- `ExpressionWithFlags.setFlags` — `org/h2/expression/ExpressionWithFlags.java:19`

### `ExpressionWithVariableParameters` — `org/h2/expression/ExpressionWithVariableParameters.java:13`

- `ExpressionWithVariableParameters.addParameter` — `org/h2/expression/ExpressionWithVariableParameters.java:21`
- `ExpressionWithVariableParameters.doneWithParameters` — `org/h2/expression/ExpressionWithVariableParameters.java:31`

### `FieldReference` — `org/h2/expression/FieldReference.java:27`

- `FieldReference.getUnenclosedSQL` — `org/h2/expression/FieldReference.java:39`
- `FieldReference.getValue` — `org/h2/expression/FieldReference.java:44`
- `FieldReference.optimize` — `org/h2/expression/FieldReference.java:63`

### `Format` — `org/h2/expression/Format.java:17`

- `Format.applyJSON` — `org/h2/expression/Format.java:59`
- `Format.getColumnName` — `org/h2/expression/Format.java:107`
- `Format.getNullable` — `org/h2/expression/Format.java:97`
- `Format.getTableName` — `org/h2/expression/Format.java:102`
- `Format.getUnenclosedSQL` — `org/h2/expression/Format.java:92`
- `Format.getValue` — `org/h2/expression/Format.java:37`
- `Format.isIdentity` — `org/h2/expression/Format.java:87`
- `Format.optimize` — `org/h2/expression/Format.java:74`

### `IntervalOperation` — `org/h2/expression/IntervalOperation.java:41`

- `IntervalOperation.getUnenclosedSQL` — `org/h2/expression/IntervalOperation.java:156`
- `IntervalOperation.getValue` — `org/h2/expression/IntervalOperation.java:199`
- `IntervalOperation.needParentheses` — `org/h2/expression/IntervalOperation.java:151`
- `IntervalOperation.optimize` — `org/h2/expression/IntervalOperation.java:371`

### `Operation0` — `org/h2/expression/Operation0.java:15`

- `Operation0.mapColumns` — `org/h2/expression/Operation0.java:21`
- `Operation0.optimize` — `org/h2/expression/Operation0.java:26`
- `Operation0.setEvaluatable` — `org/h2/expression/Operation0.java:31`
- `Operation0.updateAggregate` — `org/h2/expression/Operation0.java:36`

### `Operation1` — `org/h2/expression/Operation1.java:16`

- `Operation1.getCost` — `org/h2/expression/Operation1.java:58`
- `Operation1.getSubexpression` — `org/h2/expression/Operation1.java:68`
- `Operation1.getSubexpressionCount` — `org/h2/expression/Operation1.java:63`
- `Operation1.getType` — `org/h2/expression/Operation1.java:33`
- `Operation1.isEverything` — `org/h2/expression/Operation1.java:53`
- `Operation1.mapColumns` — `org/h2/expression/Operation1.java:38`
- `Operation1.setEvaluatable` — `org/h2/expression/Operation1.java:43`
- `Operation1.updateAggregate` — `org/h2/expression/Operation1.java:48`

### `Operation1_2` — `org/h2/expression/Operation1_2.java:16`

- `Operation1_2.getCost` — `org/h2/expression/Operation1_2.java:73`
- `Operation1_2.getSubexpression` — `org/h2/expression/Operation1_2.java:87`
- `Operation1_2.getSubexpressionCount` — `org/h2/expression/Operation1_2.java:82`
- `Operation1_2.getType` — `org/h2/expression/Operation1_2.java:39`
- `Operation1_2.isEverything` — `org/h2/expression/Operation1_2.java:68`
- `Operation1_2.mapColumns` — `org/h2/expression/Operation1_2.java:44`
- `Operation1_2.setEvaluatable` — `org/h2/expression/Operation1_2.java:52`
- `Operation1_2.updateAggregate` — `org/h2/expression/Operation1_2.java:60`

### `Operation2` — `org/h2/expression/Operation2.java:16`

- `Operation2.getCost` — `org/h2/expression/Operation2.java:67`
- `Operation2.getSubexpression` — `org/h2/expression/Operation2.java:77`
- `Operation2.getSubexpressionCount` — `org/h2/expression/Operation2.java:72`
- `Operation2.getType` — `org/h2/expression/Operation2.java:39`
- `Operation2.isEverything` — `org/h2/expression/Operation2.java:62`
- `Operation2.mapColumns` — `org/h2/expression/Operation2.java:44`
- `Operation2.setEvaluatable` — `org/h2/expression/Operation2.java:50`
- `Operation2.updateAggregate` — `org/h2/expression/Operation2.java:56`

### `OperationN` — `org/h2/expression/OperationN.java:20`

- `OperationN.addParameter` — `org/h2/expression/OperationN.java:42`
- `OperationN.doneWithParameters` — `org/h2/expression/OperationN.java:51`
- `OperationN.getCost` — `org/h2/expression/OperationN.java:183`
- `OperationN.getSubexpression` — `org/h2/expression/OperationN.java:197`
- `OperationN.getSubexpressionCount` — `org/h2/expression/OperationN.java:192`
- `OperationN.getType` — `org/h2/expression/OperationN.java:58`
- `OperationN.isEverything` — `org/h2/expression/OperationN.java:173`
- `OperationN.mapColumns` — `org/h2/expression/OperationN.java:63`
- `OperationN.setEvaluatable` — `org/h2/expression/OperationN.java:159`
- `OperationN.updateAggregate` — `org/h2/expression/OperationN.java:166`

### `Parameter` — `org/h2/expression/Parameter.java:23`

- `Parameter.checkSet` — `org/h2/expression/Parameter.java:95`
- `Parameter.getCost` — `org/h2/expression/Parameter.java:127`
- `Parameter.getIndex` — `org/h2/expression/Parameter.java:140`
- `Parameter.getMaxIndex` — `org/h2/expression/Parameter.java:32`
- `Parameter.getNotIfPossible` — `org/h2/expression/Parameter.java:132`
- `Parameter.getParamValue` — `org/h2/expression/Parameter.java:70`
- `Parameter.getType` — `org/h2/expression/Parameter.java:84`
- `Parameter.getUnenclosedSQL` — `org/h2/expression/Parameter.java:54`
- `Parameter.getValue` — `org/h2/expression/Parameter.java:79`
- `Parameter.isEverything` — `org/h2/expression/Parameter.java:117`
- `Parameter.isValueSet` — `org/h2/expression/Parameter.java:112`
- `Parameter.optimize` — `org/h2/expression/Parameter.java:102`
- `Parameter.setColumn` — `org/h2/expression/Parameter.java:136`
- `Parameter.setValue` — `org/h2/expression/Parameter.java:59`

### `ParameterInterface` — `org/h2/expression/ParameterInterface.java:15`

- `ParameterInterface.checkSet` — `org/h2/expression/ParameterInterface.java:37`
- `ParameterInterface.getNullable` — `org/h2/expression/ParameterInterface.java:59`
- `ParameterInterface.getParamValue` — `org/h2/expression/ParameterInterface.java:30`
- `ParameterInterface.getType` — `org/h2/expression/ParameterInterface.java:52`
- `ParameterInterface.isValueSet` — `org/h2/expression/ParameterInterface.java:44`
- `ParameterInterface.setValue` — `org/h2/expression/ParameterInterface.java:23`

### `ParameterRemote` — `org/h2/expression/ParameterRemote.java:21`

- `ParameterRemote.checkSet` — `org/h2/expression/ParameterRemote.java:46`
- `ParameterRemote.getNullable` — `org/h2/expression/ParameterRemote.java:63`
- `ParameterRemote.getParamValue` — `org/h2/expression/ParameterRemote.java:41`
- `ParameterRemote.getType` — `org/h2/expression/ParameterRemote.java:58`
- `ParameterRemote.isValueSet` — `org/h2/expression/ParameterRemote.java:53`
- `ParameterRemote.readMetaData` — `org/h2/expression/ParameterRemote.java:73`
- `ParameterRemote.setValue` — `org/h2/expression/ParameterRemote.java:33`
- `ParameterRemote.writeMetaData` — `org/h2/expression/ParameterRemote.java:85`

### `Rownum` — `org/h2/expression/Rownum.java:18`

- `Rownum.getCost` — `org/h2/expression/Rownum.java:71`
- `Rownum.getType` — `org/h2/expression/Rownum.java:37`
- `Rownum.getUnenclosedSQL` — `org/h2/expression/Rownum.java:42`
- `Rownum.getValue` — `org/h2/expression/Rownum.java:32`
- `Rownum.isEverything` — `org/h2/expression/Rownum.java:52`
- `Rownum.optimize` — `org/h2/expression/Rownum.java:47`

### `SearchedCase` — `org/h2/expression/SearchedCase.java:16`

- `SearchedCase.getUnenclosedSQL` — `org/h2/expression/SearchedCase.java:79`
- `SearchedCase.getValue` — `org/h2/expression/SearchedCase.java:27`
- `SearchedCase.optimize` — `org/h2/expression/SearchedCase.java:41`

### `SequenceValue` — `org/h2/expression/SequenceValue.java:19`

- `SequenceValue.getCost` — `org/h2/expression/SequenceValue.java:99`
- `SequenceValue.getType` — `org/h2/expression/SequenceValue.java:68`
- `SequenceValue.getUnenclosedSQL` — `org/h2/expression/SequenceValue.java:73`
- `SequenceValue.getValue` — `org/h2/expression/SequenceValue.java:63`
- `SequenceValue.isEverything` — `org/h2/expression/SequenceValue.java:79`
- `SequenceValue.optimize` — `org/h2/expression/SequenceValue.java:54`

### `SimpleCase` — `org/h2/expression/SimpleCase.java:18`

- `SimpleCase.getCost` — `org/h2/expression/SimpleCase.java:235`
- `SimpleCase.getSubexpression` — `org/h2/expression/SimpleCase.java:263`
- `SimpleCase.getSubexpressionCount` — `org/h2/expression/SimpleCase.java:251`
- `SimpleCase.getType` — `org/h2/expression/SimpleCase.java:167`
- `SimpleCase.getUnenclosedSQL` — `org/h2/expression/SimpleCase.java:147`
- `SimpleCase.getValue` — `org/h2/expression/SimpleCase.java:58`
- `SimpleCase.isEverything` — `org/h2/expression/SimpleCase.java:214`
- `SimpleCase.mapColumns` — `org/h2/expression/SimpleCase.java:172`
- `SimpleCase.optimize` — `org/h2/expression/SimpleCase.java:74`
- `SimpleCase.setEvaluatable` — `org/h2/expression/SimpleCase.java:186`
- `SimpleCase.setWhen` — `org/h2/expression/SimpleCase.java:37`
- `SimpleCase.updateAggregate` — `org/h2/expression/SimpleCase.java:200`

### `Subquery` — `org/h2/expression/Subquery.java:29`

- `Subquery.getAllRows` — `org/h2/expression/Subquery.java:78`
- `Subquery.getCost` — `org/h2/expression/Subquery.java:173`
- `Subquery.getQuery` — `org/h2/expression/Subquery.java:168`
- `Subquery.getType` — `org/h2/expression/Subquery.java:97`
- `Subquery.getTypeIfStaticallyKnown` — `org/h2/expression/Subquery.java:178`
- `Subquery.getUnenclosedSQL` — `org/h2/expression/Subquery.java:154`
- `Subquery.getValue` — `org/h2/expression/Subquery.java:55`
- `Subquery.isConstant` — `org/h2/expression/Subquery.java:188`
- `Subquery.isEverything` — `org/h2/expression/Subquery.java:164`
- `Subquery.mapColumns` — `org/h2/expression/Subquery.java:102`
- `Subquery.optimize` — `org/h2/expression/Subquery.java:110`
- `Subquery.setAllRows` — `org/h2/expression/Subquery.java:50`
- `Subquery.setEvaluatable` — `org/h2/expression/Subquery.java:149`
- `Subquery.updateAggregate` — `org/h2/expression/Subquery.java:159`

### `TimeZoneOperation` — `org/h2/expression/TimeZoneOperation.java:24`

- `TimeZoneOperation.getUnenclosedSQL` — `org/h2/expression/TimeZoneOperation.java:31`
- `TimeZoneOperation.getValue` — `org/h2/expression/TimeZoneOperation.java:42`
- `TimeZoneOperation.isEverything` — `org/h2/expression/TimeZoneOperation.java:165`
- `TimeZoneOperation.optimize` — `org/h2/expression/TimeZoneOperation.java:127`
- `TimeZoneOperation.parseInterval` — `org/h2/expression/TimeZoneOperation.java:113`

### `TypedValueExpression` — `org/h2/expression/TypedValueExpression.java:18`

- `TypedValueExpression.get` — `org/h2/expression/TypedValueExpression.java:35`
- `TypedValueExpression.getType` — `org/h2/expression/TypedValueExpression.java:83`
- `TypedValueExpression.getTypedIfNull` — `org/h2/expression/TypedValueExpression.java:49`
- `TypedValueExpression.getUnenclosedSQL` — `org/h2/expression/TypedValueExpression.java:88`
- `TypedValueExpression.isNullConstant` — `org/h2/expression/TypedValueExpression.java:99`

### `UnaryOperation` — `org/h2/expression/UnaryOperation.java:16`

- `UnaryOperation.getUnenclosedSQL` — `org/h2/expression/UnaryOperation.java:28`
- `UnaryOperation.getValue` — `org/h2/expression/UnaryOperation.java:35`
- `UnaryOperation.needParentheses` — `org/h2/expression/UnaryOperation.java:23`
- `UnaryOperation.optimize` — `org/h2/expression/UnaryOperation.java:41`

### `ValueExpression` — `org/h2/expression/ValueExpression.java:20`

- `ValueExpression.createIndexConditions` — `org/h2/expression/ValueExpression.java:103`
- `ValueExpression.get` — `org/h2/expression/ValueExpression.java:59`
- `ValueExpression.getBoolean` — `org/h2/expression/ValueExpression.java:75`
- `ValueExpression.getCost` — `org/h2/expression/ValueExpression.java:153`
- `ValueExpression.getNotIfPossible` — `org/h2/expression/ValueExpression.java:110`
- `ValueExpression.getType` — `org/h2/expression/ValueExpression.java:98`
- `ValueExpression.getTypeIfStaticallyKnown` — `org/h2/expression/ValueExpression.java:118`
- `ValueExpression.getUnenclosedSQL` — `org/h2/expression/ValueExpression.java:138`
- `ValueExpression.getValue` — `org/h2/expression/ValueExpression.java:93`
- `ValueExpression.isConstant` — `org/h2/expression/ValueExpression.java:123`
- `ValueExpression.isEverything` — `org/h2/expression/ValueExpression.java:148`
- `ValueExpression.isNullConstant` — `org/h2/expression/ValueExpression.java:128`
- `ValueExpression.isValueSet` — `org/h2/expression/ValueExpression.java:133`

### `Variable` — `org/h2/expression/Variable.java:16`

- `Variable.getCost` — `org/h2/expression/Variable.java:27`
- `Variable.getName` — `org/h2/expression/Variable.java:57`
- `Variable.getType` — `org/h2/expression/Variable.java:37`
- `Variable.getUnenclosedSQL` — `org/h2/expression/Variable.java:32`
- `Variable.getValue` — `org/h2/expression/Variable.java:42`
- `Variable.isEverything` — `org/h2/expression/Variable.java:48`

### `Wildcard` — `org/h2/expression/Wildcard.java:26`

- `Wildcard.getCost` — `org/h2/expression/Wildcard.java:131`
- `Wildcard.getExceptColumns` — `org/h2/expression/Wildcard.java:38`
- `Wildcard.getSchemaName` — `org/h2/expression/Wildcard.java:101`
- `Wildcard.getTableAlias` — `org/h2/expression/Wildcard.java:96`
- `Wildcard.getType` — `org/h2/expression/Wildcard.java:72`
- `Wildcard.getUnenclosedSQL` — `org/h2/expression/Wildcard.java:106`
- `Wildcard.getValue` — `org/h2/expression/Wildcard.java:67`
- `Wildcard.isEverything` — `org/h2/expression/Wildcard.java:123`
- `Wildcard.mapColumns` — `org/h2/expression/Wildcard.java:77`
- `Wildcard.mapExceptColumns` — `org/h2/expression/Wildcard.java:52`
- `Wildcard.optimize` — `org/h2/expression/Wildcard.java:86`
- `Wildcard.setEvaluatable` — `org/h2/expression/Wildcard.java:91`
- `Wildcard.setExceptColumns` — `org/h2/expression/Wildcard.java:42`
- `Wildcard.updateAggregate` — `org/h2/expression/Wildcard.java:118`

## org.h2.expression.aggregate

### `AbstractAggregate` — `org/h2/expression/aggregate/AbstractAggregate.java:30`

- `AbstractAggregate.getFilterCondition` — `org/h2/expression/aggregate/AbstractAggregate.java:68`
- `AbstractAggregate.getSubexpression` — `org/h2/expression/aggregate/AbstractAggregate.java:329`
- `AbstractAggregate.getSubexpressionCount` — `org/h2/expression/aggregate/AbstractAggregate.java:324`
- `AbstractAggregate.getType` — `org/h2/expression/aggregate/AbstractAggregate.java:83`
- `AbstractAggregate.isAggregate` — `org/h2/expression/aggregate/AbstractAggregate.java:59`
- `AbstractAggregate.mapColumnsAnalysis` — `org/h2/expression/aggregate/AbstractAggregate.java:88`
- `AbstractAggregate.optimize` — `org/h2/expression/aggregate/AbstractAggregate.java:99`
- `AbstractAggregate.setEvaluatable` — `org/h2/expression/aggregate/AbstractAggregate.java:110`
- `AbstractAggregate.setFilterCondition` — `org/h2/expression/aggregate/AbstractAggregate.java:78`

### `Aggregate` — `org/h2/expression/aggregate/Aggregate.java:69`

- `Aggregate.getAggregateType` — `org/h2/expression/aggregate/Aggregate.java:201`
- `Aggregate.getAggregatedValue` — `org/h2/expression/aggregate/Aggregate.java:571`
- `Aggregate.getCost` — `org/h2/expression/aggregate/Aggregate.java:1374`
- `Aggregate.getExtraArguments` — `org/h2/expression/aggregate/Aggregate.java:238`
- `Aggregate.getFlags` — `org/h2/expression/aggregate/Aggregate.java:248`
- `Aggregate.getSelect` — `org/h2/expression/aggregate/Aggregate.java:1394`
- `Aggregate.getUnenclosedSQL` — `org/h2/expression/aggregate/Aggregate.java:1218`
- `Aggregate.getValue` — `org/h2/expression/aggregate/Aggregate.java:518`
- `Aggregate.isDistinct` — `org/h2/expression/aggregate/Aggregate.java:1403`
- `Aggregate.isEverything` — `org/h2/expression/aggregate/Aggregate.java:1319`
- `Aggregate.mapColumnsAnalysis` — `org/h2/expression/aggregate/Aggregate.java:951`
- `Aggregate.optimize` — `org/h2/expression/aggregate/Aggregate.java:961`
- `Aggregate.setEvaluatable` — `org/h2/expression/aggregate/Aggregate.java:1208`
- `Aggregate.setExtraArguments` — `org/h2/expression/aggregate/Aggregate.java:229`
- `Aggregate.setFlags` — `org/h2/expression/aggregate/Aggregate.java:243`
- `Aggregate.setOrderByList` — `org/h2/expression/aggregate/Aggregate.java:211`

### `AggregateType` — `org/h2/expression/aggregate/AggregateType.java:11`


### `JavaAggregate` — `org/h2/expression/aggregate/JavaAggregate.java:29`

- `JavaAggregate.getAggregatedValue` — `org/h2/expression/aggregate/JavaAggregate.java:116`
- `JavaAggregate.getCost` — `org/h2/expression/aggregate/JavaAggregate.java:42`
- `JavaAggregate.getUnenclosedSQL` — `org/h2/expression/aggregate/JavaAggregate.java:54`
- `JavaAggregate.isEverything` — `org/h2/expression/aggregate/JavaAggregate.java:61`
- `JavaAggregate.optimize` — `org/h2/expression/aggregate/JavaAggregate.java:86`

### `ListaggArguments` — `org/h2/expression/aggregate/ListaggArguments.java:13`

- `ListaggArguments.getEffectiveFilter` — `org/h2/expression/aggregate/ListaggArguments.java:109`
- `ListaggArguments.getEffectiveSeparator` — `org/h2/expression/aggregate/ListaggArguments.java:55`
- `ListaggArguments.getFilter` — `org/h2/expression/aggregate/ListaggArguments.java:100`
- `ListaggArguments.getOnOverflowTruncate` — `org/h2/expression/aggregate/ListaggArguments.java:80`
- `ListaggArguments.getSeparator` — `org/h2/expression/aggregate/ListaggArguments.java:46`
- `ListaggArguments.isWithoutCount` — `org/h2/expression/aggregate/ListaggArguments.java:132`
- `ListaggArguments.setFilter` — `org/h2/expression/aggregate/ListaggArguments.java:91`
- `ListaggArguments.setOnOverflowTruncate` — `org/h2/expression/aggregate/ListaggArguments.java:70`
- `ListaggArguments.setSeparator` — `org/h2/expression/aggregate/ListaggArguments.java:37`
- `ListaggArguments.setWithoutCount` — `org/h2/expression/aggregate/ListaggArguments.java:123`

## org.h2.expression.analysis

### `DataAnalysisOperation` — `org/h2/expression/analysis/DataAnalysisOperation.java:29`

- `DataAnalysisOperation.getOverCondition` — `org/h2/expression/analysis/DataAnalysisOperation.java:97`
- `DataAnalysisOperation.getValue` — `org/h2/expression/analysis/DataAnalysisOperation.java:388`
- `DataAnalysisOperation.isAggregate` — `org/h2/expression/analysis/DataAnalysisOperation.java:117`
- `DataAnalysisOperation.isEverything` — `org/h2/expression/analysis/DataAnalysisOperation.java:371`
- `DataAnalysisOperation.mapColumns` — `org/h2/expression/analysis/DataAnalysisOperation.java:129`
- `DataAnalysisOperation.optimize` — `org/h2/expression/analysis/DataAnalysisOperation.java:161`
- `DataAnalysisOperation.setEvaluatable` — `org/h2/expression/analysis/DataAnalysisOperation.java:222`
- `DataAnalysisOperation.setOverCondition` — `org/h2/expression/analysis/DataAnalysisOperation.java:107`
- `DataAnalysisOperation.updateAggregate` — `org/h2/expression/analysis/DataAnalysisOperation.java:229`

### `PartitionData` — `org/h2/expression/analysis/PartitionData.java:15`


### `Window` — `org/h2/expression/analysis/Window.java:28`

- `Window.appendOrderBy` — `org/h2/expression/analysis/Window.java:51`
- `Window.getCurrentKey` — `org/h2/expression/analysis/Window.java:256`
- `Window.getOrderBy` — `org/h2/expression/analysis/Window.java:213`
- `Window.getSQL` — `org/h2/expression/analysis/Window.java:287`
- `Window.getWindowFrame` — `org/h2/expression/analysis/Window.java:222`
- `Window.isOrdered` — `org/h2/expression/analysis/Window.java:233`
- `Window.mapColumns` — `org/h2/expression/analysis/Window.java:105`
- `Window.optimize` — `org/h2/expression/analysis/Window.java:152`
- `Window.setEvaluatable` — `org/h2/expression/analysis/Window.java:195`
- `Window.toString` — `org/h2/expression/analysis/Window.java:334`
- `Window.updateAggregate` — `org/h2/expression/analysis/Window.java:317`

### `WindowFrame` — `org/h2/expression/analysis/WindowFrame.java:28`

- `WindowFrame.getEndIndex` — `org/h2/expression/analysis/WindowFrame.java:239`
- `WindowFrame.getExclusion` — `org/h2/expression/analysis/WindowFrame.java:439`
- `WindowFrame.getFollowing` — `org/h2/expression/analysis/WindowFrame.java:430`
- `WindowFrame.getSQL` — `org/h2/expression/analysis/WindowFrame.java:861`
- `WindowFrame.getStartIndex` — `org/h2/expression/analysis/WindowFrame.java:571`
- `WindowFrame.getStarting` — `org/h2/expression/analysis/WindowFrame.java:421`
- `WindowFrame.getUnits` — `org/h2/expression/analysis/WindowFrame.java:412`
- `WindowFrame.hasNext` — `org/h2/expression/analysis/WindowFrame.java:53`
- `WindowFrame.isValid` — `org/h2/expression/analysis/WindowFrame.java:448`
- `WindowFrame.isVariableBounds` — `org/h2/expression/analysis/WindowFrame.java:461`
- `WindowFrame.iterator` — `org/h2/expression/analysis/WindowFrame.java:208`
- `WindowFrame.next` — `org/h2/expression/analysis/WindowFrame.java:58`

### `WindowFrameBound` — `org/h2/expression/analysis/WindowFrameBound.java:15`

- `WindowFrameBound.getExpressionIndex` — `org/h2/expression/analysis/WindowFrameBound.java:84`
- `WindowFrameBound.getSQL` — `org/h2/expression/analysis/WindowFrameBound.java:157`
- `WindowFrameBound.getType` — `org/h2/expression/analysis/WindowFrameBound.java:47`
- `WindowFrameBound.getValue` — `org/h2/expression/analysis/WindowFrameBound.java:56`
- `WindowFrameBound.isParameterized` — `org/h2/expression/analysis/WindowFrameBound.java:65`
- `WindowFrameBound.isVariable` — `org/h2/expression/analysis/WindowFrameBound.java:75`

### `WindowFrameBoundType` — `org/h2/expression/analysis/WindowFrameBoundType.java:11`

- `WindowFrameBoundType.getSQL` — `org/h2/expression/analysis/WindowFrameBoundType.java:50`

### `WindowFrameExclusion` — `org/h2/expression/analysis/WindowFrameExclusion.java:11`

- `WindowFrameExclusion.getSQL` — `org/h2/expression/analysis/WindowFrameExclusion.java:58`
- `WindowFrameExclusion.isGroupOrNoOthers` — `org/h2/expression/analysis/WindowFrameExclusion.java:48`

### `WindowFrameUnits` — `org/h2/expression/analysis/WindowFrameUnits.java:11`

- `WindowFrameUnits.getSQL` — `org/h2/expression/analysis/WindowFrameUnits.java:36`

### `WindowFunction` — `org/h2/expression/analysis/WindowFunction.java:29`

- `WindowFunction.getCost` — `org/h2/expression/analysis/WindowFunction.java:534`
- `WindowFunction.getFunctionType` — `org/h2/expression/analysis/WindowFunction.java:122`
- `WindowFunction.getMaxArgumentCount` — `org/h2/expression/analysis/WindowFunction.java:69`
- `WindowFunction.getMinArgumentCount` — `org/h2/expression/analysis/WindowFunction.java:46`
- `WindowFunction.getType` — `org/h2/expression/analysis/WindowFunction.java:486`
- `WindowFunction.getUnenclosedSQL` — `org/h2/expression/analysis/WindowFunction.java:509`
- `WindowFunction.isAggregate` — `org/h2/expression/analysis/WindowFunction.java:147`
- `WindowFunction.mapColumnsAnalysis` — `org/h2/expression/analysis/WindowFunction.java:421`
- `WindowFunction.optimize` — `org/h2/expression/analysis/WindowFunction.java:431`
- `WindowFunction.setEvaluatable` — `org/h2/expression/analysis/WindowFunction.java:476`
- `WindowFunction.setFromLast` — `org/h2/expression/analysis/WindowFunction.java:132`
- `WindowFunction.setIgnoreNulls` — `org/h2/expression/analysis/WindowFunction.java:142`

### `WindowFunctionType` — `org/h2/expression/analysis/WindowFunctionType.java:11`

- `WindowFunctionType.get` — `org/h2/expression/analysis/WindowFunctionType.java:82`
- `WindowFunctionType.getSQL` — `org/h2/expression/analysis/WindowFunctionType.java:119`
- `WindowFunctionType.requiresWindowOrdering` — `org/h2/expression/analysis/WindowFunctionType.java:129`

## org.h2.expression.condition

### `BetweenPredicate` — `org/h2/expression/condition/BetweenPredicate.java:23`

- `BetweenPredicate.createIndexConditions` — `org/h2/expression/condition/BetweenPredicate.java:150`
- `BetweenPredicate.getCost` — `org/h2/expression/condition/BetweenPredicate.java:184`
- `BetweenPredicate.getNotIfPossible` — `org/h2/expression/condition/BetweenPredicate.java:142`
- `BetweenPredicate.getSubexpression` — `org/h2/expression/condition/BetweenPredicate.java:194`
- `BetweenPredicate.getSubexpressionCount` — `org/h2/expression/condition/BetweenPredicate.java:189`
- `BetweenPredicate.getUnenclosedSQL` — `org/h2/expression/condition/BetweenPredicate.java:51`
- `BetweenPredicate.getValue` — `org/h2/expression/condition/BetweenPredicate.java:104`
- `BetweenPredicate.getWhenSQL` — `org/h2/expression/condition/BetweenPredicate.java:56`
- `BetweenPredicate.getWhenValue` — `org/h2/expression/condition/BetweenPredicate.java:113`
- `BetweenPredicate.isEverything` — `org/h2/expression/condition/BetweenPredicate.java:179`
- `BetweenPredicate.isWhenConditionOperand` — `org/h2/expression/condition/BetweenPredicate.java:137`
- `BetweenPredicate.mapColumns` — `org/h2/expression/condition/BetweenPredicate.java:172`
- `BetweenPredicate.needParentheses` — `org/h2/expression/condition/BetweenPredicate.java:46`
- `BetweenPredicate.optimize` — `org/h2/expression/condition/BetweenPredicate.java:69`
- `BetweenPredicate.setEvaluatable` — `org/h2/expression/condition/BetweenPredicate.java:158`
- `BetweenPredicate.updateAggregate` — `org/h2/expression/condition/BetweenPredicate.java:165`

### `CompareLike` — `org/h2/expression/condition/CompareLike.java:35`

- `CompareLike.createIndexConditions` — `org/h2/expression/condition/CompareLike.java:221`
- `CompareLike.getCost` — `org/h2/expression/condition/CompareLike.java:617`
- `CompareLike.getNotIfPossible` — `org/h2/expression/condition/CompareLike.java:576`
- `CompareLike.getSubexpression` — `org/h2/expression/condition/CompareLike.java:627`
- `CompareLike.getSubexpressionCount` — `org/h2/expression/condition/CompareLike.java:622`
- `CompareLike.getUnenclosedSQL` — `org/h2/expression/condition/CompareLike.java:119`
- `CompareLike.getValue` — `org/h2/expression/condition/CompareLike.java:297`
- `CompareLike.getWhenSQL` — `org/h2/expression/condition/CompareLike.java:124`
- `CompareLike.getWhenValue` — `org/h2/expression/condition/CompareLike.java:302`
- `CompareLike.initPattern` — `org/h2/expression/condition/CompareLike.java:459`
- `CompareLike.isEverything` — `org/h2/expression/condition/CompareLike.java:611`
- `CompareLike.isWhenConditionOperand` — `org/h2/expression/condition/CompareLike.java:423`
- `CompareLike.mapColumns` — `org/h2/expression/condition/CompareLike.java:584`
- `CompareLike.needParentheses` — `org/h2/expression/condition/CompareLike.java:114`
- `CompareLike.optimize` — `org/h2/expression/condition/CompareLike.java:148`
- `CompareLike.setEvaluatable` — `org/h2/expression/condition/CompareLike.java:593`
- `CompareLike.test` — `org/h2/expression/condition/CompareLike.java:435`
- `CompareLike.updateAggregate` — `org/h2/expression/condition/CompareLike.java:602`

### `Comparison` — `org/h2/expression/condition/Comparison.java:39`

- `Comparison.createIndexConditions` — `org/h2/expression/condition/Comparison.java:398`
- `Comparison.getCost` — `org/h2/expression/condition/Comparison.java:583`
- `Comparison.getNotIfPossible` — `org/h2/expression/condition/Comparison.java:367`
- `Comparison.getSubexpression` — `org/h2/expression/condition/Comparison.java:689`
- `Comparison.getSubexpressionCount` — `org/h2/expression/condition/Comparison.java:684`
- `Comparison.getUnenclosedSQL` — `org/h2/expression/condition/Comparison.java:133`
- `Comparison.getValue` — `org/h2/expression/condition/Comparison.java:225`
- `Comparison.getWhenSQL` — `org/h2/expression/condition/Comparison.java:138`
- `Comparison.getWhenValue` — `org/h2/expression/condition/Comparison.java:235`
- `Comparison.isEverything` — `org/h2/expression/condition/Comparison.java:578`
- `Comparison.isSafeIndexCondition` — `org/h2/expression/condition/Comparison.java:404`
- `Comparison.isWhenConditionOperand` — `org/h2/expression/condition/Comparison.java:341`
- `Comparison.mapColumns` — `org/h2/expression/condition/Comparison.java:572`
- `Comparison.needParentheses` — `org/h2/expression/condition/Comparison.java:128`
- `Comparison.optimize` — `org/h2/expression/condition/Comparison.java:147`
- `Comparison.setEvaluatable` — `org/h2/expression/condition/Comparison.java:556`
- `Comparison.updateAggregate` — `org/h2/expression/condition/Comparison.java:564`

### `ConditionAndOr` — `org/h2/expression/condition/ConditionAndOr.java:23`

- `ConditionAndOr.addFilterConditions` — `org/h2/expression/condition/ConditionAndOr.java:278`
- `ConditionAndOr.createIndexConditions` — `org/h2/expression/condition/ConditionAndOr.java:78`
- `ConditionAndOr.getCost` — `org/h2/expression/condition/ConditionAndOr.java:311`
- `ConditionAndOr.getNotIfPossible` — `org/h2/expression/condition/ConditionAndOr.java:89`
- `ConditionAndOr.getSubexpression` — `org/h2/expression/condition/ConditionAndOr.java:321`
- `ConditionAndOr.getSubexpressionCount` — `org/h2/expression/condition/ConditionAndOr.java:316`
- `ConditionAndOr.getUnenclosedSQL` — `org/h2/expression/condition/ConditionAndOr.java:62`
- `ConditionAndOr.getValue` — `org/h2/expression/condition/ConditionAndOr.java:105`
- `ConditionAndOr.isEverything` — `org/h2/expression/condition/ConditionAndOr.java:306`
- `ConditionAndOr.mapColumns` — `org/h2/expression/condition/ConditionAndOr.java:288`
- `ConditionAndOr.needParentheses` — `org/h2/expression/condition/ConditionAndOr.java:57`
- `ConditionAndOr.optimize` — `org/h2/expression/condition/ConditionAndOr.java:133`
- `ConditionAndOr.setEvaluatable` — `org/h2/expression/condition/ConditionAndOr.java:294`
- `ConditionAndOr.updateAggregate` — `org/h2/expression/condition/ConditionAndOr.java:300`

### `ConditionAndOrN` — `org/h2/expression/condition/ConditionAndOrN.java:29`

- `ConditionAndOrN.addFilterConditions` — `org/h2/expression/condition/ConditionAndOrN.java:282`
- `ConditionAndOrN.compare` — `org/h2/expression/condition/ConditionAndOrN.java:156`
- `ConditionAndOrN.createIndexConditions` — `org/h2/expression/condition/ConditionAndOrN.java:94`
- `ConditionAndOrN.getCost` — `org/h2/expression/condition/ConditionAndOrN.java:324`
- `ConditionAndOrN.getNotIfPossible` — `org/h2/expression/condition/ConditionAndOrN.java:108`
- `ConditionAndOrN.getSubexpression` — `org/h2/expression/condition/ConditionAndOrN.java:338`
- `ConditionAndOrN.getSubexpressionCount` — `org/h2/expression/condition/ConditionAndOrN.java:333`
- `ConditionAndOrN.getUnenclosedSQL` — `org/h2/expression/condition/ConditionAndOrN.java:74`
- `ConditionAndOrN.getValue` — `org/h2/expression/condition/ConditionAndOrN.java:124`
- `ConditionAndOrN.isEverything` — `org/h2/expression/condition/ConditionAndOrN.java:314`
- `ConditionAndOrN.mapColumns` — `org/h2/expression/condition/ConditionAndOrN.java:293`
- `ConditionAndOrN.needParentheses` — `org/h2/expression/condition/ConditionAndOrN.java:69`
- `ConditionAndOrN.optimize` — `org/h2/expression/condition/ConditionAndOrN.java:163`
- `ConditionAndOrN.setEvaluatable` — `org/h2/expression/condition/ConditionAndOrN.java:300`
- `ConditionAndOrN.updateAggregate` — `org/h2/expression/condition/ConditionAndOrN.java:307`

### `ConditionInArray` — `org/h2/expression/condition/ConditionInArray.java:29`

- `ConditionInArray.createIndexConditions` — `org/h2/expression/condition/ConditionInArray.java:167`
- `ConditionInArray.get` — `org/h2/expression/condition/ConditionInArray.java:39`
- `ConditionInArray.getCost` — `org/h2/expression/condition/ConditionInArray.java:248`
- `ConditionInArray.getNotIfPossible` — `org/h2/expression/condition/ConditionInArray.java:143`
- `ConditionInArray.getUnenclosedSQL` — `org/h2/expression/condition/ConditionInArray.java:225`
- `ConditionInArray.getValue` — `org/h2/expression/condition/ConditionInArray.java:78`
- `ConditionInArray.getWhenSQL` — `org/h2/expression/condition/ConditionInArray.java:230`
- `ConditionInArray.getWhenValue` — `org/h2/expression/condition/ConditionInArray.java:83`
- `ConditionInArray.isEverything` — `org/h2/expression/condition/ConditionInArray.java:243`
- `ConditionInArray.isWhenConditionOperand` — `org/h2/expression/condition/ConditionInArray.java:138`
- `ConditionInArray.mapColumns` — `org/h2/expression/condition/ConditionInArray.java:151`
- `ConditionInArray.needParentheses` — `org/h2/expression/condition/ConditionInArray.java:220`
- `ConditionInArray.optimize` — `org/h2/expression/condition/ConditionInArray.java:157`
- `ConditionInArray.setEvaluatable` — `org/h2/expression/condition/ConditionInArray.java:214`
- `ConditionInArray.size` — `org/h2/expression/condition/ConditionInArray.java:51`
- `ConditionInArray.updateAggregate` — `org/h2/expression/condition/ConditionInArray.java:237`

### `ConditionInConstantSet` — `org/h2/expression/condition/ConditionInConstantSet.java:32`

- `ConditionInConstantSet.getCost` — `org/h2/expression/condition/ConditionInConstantSet.java:191`
- `ConditionInConstantSet.getNotIfPossible` — `org/h2/expression/condition/ConditionInConstantSet.java:110`
- `ConditionInConstantSet.isEverything` — `org/h2/expression/condition/ConditionInConstantSet.java:186`
- `ConditionInConstantSet.mapColumns` — `org/h2/expression/condition/ConditionInConstantSet.java:99`
- `ConditionInConstantSet.optimize` — `org/h2/expression/condition/ConditionInConstantSet.java:104`
- `ConditionInConstantSet.setEvaluatable` — `org/h2/expression/condition/ConditionInConstantSet.java:176`
- `ConditionInConstantSet.updateAggregate` — `org/h2/expression/condition/ConditionInConstantSet.java:181`

### `ConditionInList` — `org/h2/expression/condition/ConditionInList.java:31`

- `ConditionInList.getCost` — `org/h2/expression/condition/ConditionInList.java:219`
- `ConditionInList.getNotIfPossible` — `org/h2/expression/condition/ConditionInList.java:125`
- `ConditionInList.isEverything` — `org/h2/expression/condition/ConditionInList.java:202`
- `ConditionInList.mapColumns` — `org/h2/expression/condition/ConditionInList.java:67`
- `ConditionInList.optimize` — `org/h2/expression/condition/ConditionInList.java:75`
- `ConditionInList.setEvaluatable` — `org/h2/expression/condition/ConditionInList.java:186`
- `ConditionInList.updateAggregate` — `org/h2/expression/condition/ConditionInList.java:194`

### `ConditionInQuery` — `org/h2/expression/condition/ConditionInQuery.java:28`

- `ConditionInQuery.createIndexConditions` — `org/h2/expression/condition/ConditionInQuery.java:223`
- `ConditionInQuery.getCost` — `org/h2/expression/condition/ConditionInQuery.java:218`
- `ConditionInQuery.getNotIfPossible` — `org/h2/expression/condition/ConditionInQuery.java:145`
- `ConditionInQuery.getUnenclosedSQL` — `org/h2/expression/condition/ConditionInQuery.java:178`
- `ConditionInQuery.getValue` — `org/h2/expression/condition/ConditionInQuery.java:54`
- `ConditionInQuery.getWhenSQL` — `org/h2/expression/condition/ConditionInQuery.java:192`
- `ConditionInQuery.getWhenValue` — `org/h2/expression/condition/ConditionInQuery.java:59`
- `ConditionInQuery.isEverything` — `org/h2/expression/condition/ConditionInQuery.java:213`
- `ConditionInQuery.isWhenConditionOperand` — `org/h2/expression/condition/ConditionInQuery.java:140`
- `ConditionInQuery.mapColumns` — `org/h2/expression/condition/ConditionInQuery.java:153`
- `ConditionInQuery.needParentheses` — `org/h2/expression/condition/ConditionInQuery.java:173`
- `ConditionInQuery.optimize` — `org/h2/expression/condition/ConditionInQuery.java:159`
- `ConditionInQuery.setEvaluatable` — `org/h2/expression/condition/ConditionInQuery.java:167`
- `ConditionInQuery.updateAggregate` — `org/h2/expression/condition/ConditionInQuery.java:207`

### `ConditionLocalAndGlobal` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:23`

- `ConditionLocalAndGlobal.addFilterConditions` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:87`
- `ConditionLocalAndGlobal.createIndexConditions` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:51`
- `ConditionLocalAndGlobal.getCost` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:124`
- `ConditionLocalAndGlobal.getSubexpression` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:138`
- `ConditionLocalAndGlobal.getSubexpressionCount` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:133`
- `ConditionLocalAndGlobal.getUnenclosedSQL` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:41`
- `ConditionLocalAndGlobal.getValue` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:59`
- `ConditionLocalAndGlobal.isEverything` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:119`
- `ConditionLocalAndGlobal.mapColumns` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:95`
- `ConditionLocalAndGlobal.needParentheses` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:36`
- `ConditionLocalAndGlobal.optimize` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:74`
- `ConditionLocalAndGlobal.setEvaluatable` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:103`
- `ConditionLocalAndGlobal.updateAggregate` — `org/h2/expression/condition/ConditionLocalAndGlobal.java:111`

### `ConditionNot` — `org/h2/expression/condition/ConditionNot.java:21`

- `ConditionNot.getCost` — `org/h2/expression/condition/ConditionNot.java:92`
- `ConditionNot.getNotIfPossible` — `org/h2/expression/condition/ConditionNot.java:30`
- `ConditionNot.getSubexpression` — `org/h2/expression/condition/ConditionNot.java:102`
- `ConditionNot.getSubexpressionCount` — `org/h2/expression/condition/ConditionNot.java:97`
- `ConditionNot.getUnenclosedSQL` — `org/h2/expression/condition/ConditionNot.java:77`
- `ConditionNot.getValue` — `org/h2/expression/condition/ConditionNot.java:35`
- `ConditionNot.isEverything` — `org/h2/expression/condition/ConditionNot.java:87`
- `ConditionNot.mapColumns` — `org/h2/expression/condition/ConditionNot.java:44`
- `ConditionNot.needParentheses` — `org/h2/expression/condition/ConditionNot.java:72`
- `ConditionNot.optimize` — `org/h2/expression/condition/ConditionNot.java:49`
- `ConditionNot.setEvaluatable` — `org/h2/expression/condition/ConditionNot.java:67`
- `ConditionNot.updateAggregate` — `org/h2/expression/condition/ConditionNot.java:82`

### `ExistsPredicate` — `org/h2/expression/condition/ExistsPredicate.java:16`

- `ExistsPredicate.getUnenclosedSQL` — `org/h2/expression/condition/ExistsPredicate.java:29`
- `ExistsPredicate.getValue` — `org/h2/expression/condition/ExistsPredicate.java:23`

### `IsJsonPredicate` — `org/h2/expression/condition/IsJsonPredicate.java:29`

- `IsJsonPredicate.getCost` — `org/h2/expression/condition/IsJsonPredicate.java:194`
- `IsJsonPredicate.getNotIfPossible` — `org/h2/expression/condition/IsJsonPredicate.java:166`
- `IsJsonPredicate.getSubexpression` — `org/h2/expression/condition/IsJsonPredicate.java:210`
- `IsJsonPredicate.getSubexpressionCount` — `org/h2/expression/condition/IsJsonPredicate.java:205`
- `IsJsonPredicate.getUnenclosedSQL` — `org/h2/expression/condition/IsJsonPredicate.java:52`
- `IsJsonPredicate.getValue` — `org/h2/expression/condition/IsJsonPredicate.java:94`
- `IsJsonPredicate.getWhenSQL` — `org/h2/expression/condition/IsJsonPredicate.java:57`
- `IsJsonPredicate.getWhenValue` — `org/h2/expression/condition/IsJsonPredicate.java:103`
- `IsJsonPredicate.isEverything` — `org/h2/expression/condition/IsJsonPredicate.java:189`
- `IsJsonPredicate.isWhenConditionOperand` — `org/h2/expression/condition/IsJsonPredicate.java:161`
- `IsJsonPredicate.mapColumns` — `org/h2/expression/condition/IsJsonPredicate.java:184`
- `IsJsonPredicate.needParentheses` — `org/h2/expression/condition/IsJsonPredicate.java:47`
- `IsJsonPredicate.optimize` — `org/h2/expression/condition/IsJsonPredicate.java:85`
- `IsJsonPredicate.setEvaluatable` — `org/h2/expression/condition/IsJsonPredicate.java:174`
- `IsJsonPredicate.updateAggregate` — `org/h2/expression/condition/IsJsonPredicate.java:179`

### `NullPredicate` — `org/h2/expression/condition/NullPredicate.java:25`

- `NullPredicate.createIndexConditions` — `org/h2/expression/condition/NullPredicate.java:124`
- `NullPredicate.getNotIfPossible` — `org/h2/expression/condition/NullPredicate.java:107`
- `NullPredicate.getUnenclosedSQL` — `org/h2/expression/condition/NullPredicate.java:34`
- `NullPredicate.getValue` — `org/h2/expression/condition/NullPredicate.java:82`
- `NullPredicate.getWhenSQL` — `org/h2/expression/condition/NullPredicate.java:39`
- `NullPredicate.getWhenValue` — `org/h2/expression/condition/NullPredicate.java:87`
- `NullPredicate.optimize` — `org/h2/expression/condition/NullPredicate.java:44`

### `SimplePredicate` — `org/h2/expression/condition/SimplePredicate.java:18`

- `SimplePredicate.getCost` — `org/h2/expression/condition/SimplePredicate.java:76`
- `SimplePredicate.getSubexpression` — `org/h2/expression/condition/SimplePredicate.java:86`
- `SimplePredicate.getSubexpressionCount` — `org/h2/expression/condition/SimplePredicate.java:81`
- `SimplePredicate.isEverything` — `org/h2/expression/condition/SimplePredicate.java:71`
- `SimplePredicate.isWhenConditionOperand` — `org/h2/expression/condition/SimplePredicate.java:94`
- `SimplePredicate.mapColumns` — `org/h2/expression/condition/SimplePredicate.java:66`
- `SimplePredicate.needParentheses` — `org/h2/expression/condition/SimplePredicate.java:56`
- `SimplePredicate.optimize` — `org/h2/expression/condition/SimplePredicate.java:42`
- `SimplePredicate.setEvaluatable` — `org/h2/expression/condition/SimplePredicate.java:51`
- `SimplePredicate.updateAggregate` — `org/h2/expression/condition/SimplePredicate.java:61`

### `TypePredicate` — `org/h2/expression/condition/TypePredicate.java:20`

- `TypePredicate.getNotIfPossible` — `org/h2/expression/condition/TypePredicate.java:83`
- `TypePredicate.getUnenclosedSQL` — `org/h2/expression/condition/TypePredicate.java:31`
- `TypePredicate.getValue` — `org/h2/expression/condition/TypePredicate.java:63`
- `TypePredicate.getWhenSQL` — `org/h2/expression/condition/TypePredicate.java:36`
- `TypePredicate.getWhenValue` — `org/h2/expression/condition/TypePredicate.java:72`
- `TypePredicate.optimize` — `org/h2/expression/condition/TypePredicate.java:52`

### `UniquePredicate` — `org/h2/expression/condition/UniquePredicate.java:24`

- `UniquePredicate.addRow` — `org/h2/expression/condition/UniquePredicate.java:54`
- `UniquePredicate.getRowCount` — `org/h2/expression/condition/UniquePredicate.java:48`
- `UniquePredicate.getUnenclosedSQL` — `org/h2/expression/condition/UniquePredicate.java:117`
- `UniquePredicate.getValue` — `org/h2/expression/condition/UniquePredicate.java:104`
- `UniquePredicate.limitsWereApplied` — `org/h2/expression/condition/UniquePredicate.java:43`
- `UniquePredicate.optimize` — `org/h2/expression/condition/UniquePredicate.java:95`

## org.h2.expression.function

### `ArrayFunction` — `org/h2/expression/function/ArrayFunction.java:27`

- `ArrayFunction.getName` — `org/h2/expression/function/ArrayFunction.java:173`
- `ArrayFunction.getValue` — `org/h2/expression/function/ArrayFunction.java:56`
- `ArrayFunction.optimize` — `org/h2/expression/function/ArrayFunction.java:147`

### `BitFunction` — `org/h2/expression/function/BitFunction.java:33`

- `BitFunction.checkArgType` — `org/h2/expression/function/BitFunction.java:709`
- `BitFunction.getBitwise` — `org/h2/expression/function/BitFunction.java:455`
- `BitFunction.getName` — `org/h2/expression/function/BitFunction.java:725`
- `BitFunction.getValue` — `org/h2/expression/function/BitFunction.java:123`
- `BitFunction.optimize` — `org/h2/expression/function/BitFunction.java:578`

### `BuiltinFunctions` — `org/h2/expression/function/BuiltinFunctions.java:16`

- `BuiltinFunctions.isBuiltinFunction` — `org/h2/expression/function/BuiltinFunctions.java:129`

### `CSVWriteFunction` — `org/h2/expression/function/CSVWriteFunction.java:24`

- `CSVWriteFunction.getName` — `org/h2/expression/function/CSVWriteFunction.java:108`
- `CSVWriteFunction.getValue` — `org/h2/expression/function/CSVWriteFunction.java:31`
- `CSVWriteFunction.isEverything` — `org/h2/expression/function/CSVWriteFunction.java:113`
- `CSVWriteFunction.optimize` — `org/h2/expression/function/CSVWriteFunction.java:96`
- `CSVWriteFunction.setCsvDelimiterEscape` — `org/h2/expression/function/CSVWriteFunction.java:76`

### `CardinalityExpression` — `org/h2/expression/function/CardinalityExpression.java:24`

- `CardinalityExpression.getName` — `org/h2/expression/function/CardinalityExpression.java:88`
- `CardinalityExpression.getValue` — `org/h2/expression/function/CardinalityExpression.java:43`
- `CardinalityExpression.optimize` — `org/h2/expression/function/CardinalityExpression.java:78`

### `CastSpecification` — `org/h2/expression/function/CastSpecification.java:26`

- `CastSpecification.getName` — `org/h2/expression/function/CastSpecification.java:158`
- `CastSpecification.getTypeIfStaticallyKnown` — `org/h2/expression/function/CastSpecification.java:94`
- `CastSpecification.getUnenclosedSQL` — `org/h2/expression/function/CastSpecification.java:146`
- `CastSpecification.isConstant` — `org/h2/expression/function/CastSpecification.java:99`
- `CastSpecification.optimize` — `org/h2/expression/function/CastSpecification.java:79`

### `CoalesceFunction` — `org/h2/expression/function/CoalesceFunction.java:19`

- `CoalesceFunction.getName` — `org/h2/expression/function/CoalesceFunction.java:141`
- `CoalesceFunction.getUnenclosedSQL` — `org/h2/expression/function/CoalesceFunction.java:146`
- `CoalesceFunction.getValue` — `org/h2/expression/function/CoalesceFunction.java:58`
- `CoalesceFunction.optimize` — `org/h2/expression/function/CoalesceFunction.java:128`
- `CoalesceFunction.setIgnoreNulls` — `org/h2/expression/function/CoalesceFunction.java:53`

### `CompatibilitySequenceValueFunction` — `org/h2/expression/function/CompatibilitySequenceValueFunction.java:24`

- `CompatibilitySequenceValueFunction.getName` — `org/h2/expression/function/CompatibilitySequenceValueFunction.java:96`
- `CompatibilitySequenceValueFunction.getValue` — `org/h2/expression/function/CompatibilitySequenceValueFunction.java:34`
- `CompatibilitySequenceValueFunction.isEverything` — `org/h2/expression/function/CompatibilitySequenceValueFunction.java:81`
- `CompatibilitySequenceValueFunction.optimize` — `org/h2/expression/function/CompatibilitySequenceValueFunction.java:71`

### `CompressFunction` — `org/h2/expression/function/CompressFunction.java:20`

- `CompressFunction.getName` — `org/h2/expression/function/CompressFunction.java:73`
- `CompressFunction.getValue` — `org/h2/expression/function/CompressFunction.java:44`
- `CompressFunction.optimize` — `org/h2/expression/function/CompressFunction.java:60`

### `ConcatFunction` — `org/h2/expression/function/ConcatFunction.java:20`

- `ConcatFunction.getName` — `org/h2/expression/function/ConcatFunction.java:115`
- `ConcatFunction.getValue` — `org/h2/expression/function/ConcatFunction.java:48`
- `ConcatFunction.optimize` — `org/h2/expression/function/ConcatFunction.java:73`

### `CryptFunction` — `org/h2/expression/function/CryptFunction.java:24`

- `CryptFunction.getName` — `org/h2/expression/function/CryptFunction.java:83`
- `CryptFunction.getValue` — `org/h2/expression/function/CryptFunction.java:48`
- `CryptFunction.optimize` — `org/h2/expression/function/CryptFunction.java:70`

### `CurrentDateTimeValueFunction` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:19`

- `CurrentDateTimeValueFunction.getCost` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:103`
- `CurrentDateTimeValueFunction.getName` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:57`
- `CurrentDateTimeValueFunction.getType` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:98`
- `CurrentDateTimeValueFunction.getUnenclosedSQL` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:80`
- `CurrentDateTimeValueFunction.getValue` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:75`
- `CurrentDateTimeValueFunction.isEverything` — `org/h2/expression/function/CurrentDateTimeValueFunction.java:89`

### `CurrentGeneralValueSpecification` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:24`

- `CurrentGeneralValueSpecification.getCost` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:138`
- `CurrentGeneralValueSpecification.getName` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:143`
- `CurrentGeneralValueSpecification.getType` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:133`
- `CurrentGeneralValueSpecification.getUnenclosedSQL` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:119`
- `CurrentGeneralValueSpecification.getValue` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:71`
- `CurrentGeneralValueSpecification.isEverything` — `org/h2/expression/function/CurrentGeneralValueSpecification.java:124`

### `DBObjectFunction` — `org/h2/expression/function/DBObjectFunction.java:27`

- `DBObjectFunction.getName` — `org/h2/expression/function/DBObjectFunction.java:199`
- `DBObjectFunction.getValue` — `org/h2/expression/function/DBObjectFunction.java:72`
- `DBObjectFunction.isEverything` — `org/h2/expression/function/DBObjectFunction.java:190`
- `DBObjectFunction.optimize` — `org/h2/expression/function/DBObjectFunction.java:167`

### `DataTypeSQLFunction` — `org/h2/expression/function/DataTypeSQLFunction.java:28`

- `DataTypeSQLFunction.getName` — `org/h2/expression/function/DataTypeSQLFunction.java:144`
- `DataTypeSQLFunction.getValue` — `org/h2/expression/function/DataTypeSQLFunction.java:36`
- `DataTypeSQLFunction.isEverything` — `org/h2/expression/function/DataTypeSQLFunction.java:149`
- `DataTypeSQLFunction.optimize` — `org/h2/expression/function/DataTypeSQLFunction.java:137`

### `DateTimeFormatFunction` — `org/h2/expression/function/DateTimeFormatFunction.java:42`

- `DateTimeFormatFunction.equals` — `org/h2/expression/function/DateTimeFormatFunction.java:69`
- `DateTimeFormatFunction.formatDateTime` — `org/h2/expression/function/DateTimeFormatFunction.java:155`
- `DateTimeFormatFunction.getName` — `org/h2/expression/function/DateTimeFormatFunction.java:334`
- `DateTimeFormatFunction.getValue` — `org/h2/expression/function/DateTimeFormatFunction.java:119`
- `DateTimeFormatFunction.hashCode` — `org/h2/expression/function/DateTimeFormatFunction.java:59`
- `DateTimeFormatFunction.optimize` — `org/h2/expression/function/DateTimeFormatFunction.java:315`
- `DateTimeFormatFunction.parseDateTime` — `org/h2/expression/function/DateTimeFormatFunction.java:224`

### `DateTimeFunction` — `org/h2/expression/function/DateTimeFunction.java:46`

- `DateTimeFunction.dateadd` — `org/h2/expression/function/DateTimeFunction.java:656`
- `DateTimeFunction.getField` — `org/h2/expression/function/DateTimeFunction.java:241`
- `DateTimeFunction.getFieldName` — `org/h2/expression/function/DateTimeFunction.java:337`
- `DateTimeFunction.getName` — `org/h2/expression/function/DateTimeFunction.java:1076`
- `DateTimeFunction.getUnenclosedSQL` — `org/h2/expression/function/DateTimeFunction.java:1050`
- `DateTimeFunction.getValue` — `org/h2/expression/function/DateTimeFunction.java:353`
- `DateTimeFunction.optimize` — `org/h2/expression/function/DateTimeFunction.java:995`

### `DayMonthNameFunction` — `org/h2/expression/function/DayMonthNameFunction.java:24`

- `DayMonthNameFunction.getName` — `org/h2/expression/function/DayMonthNameFunction.java:103`
- `DayMonthNameFunction.getValue` — `org/h2/expression/function/DayMonthNameFunction.java:53`
- `DayMonthNameFunction.optimize` — `org/h2/expression/function/DayMonthNameFunction.java:93`

### `FileFunction` — `org/h2/expression/function/FileFunction.java:32`

- `FileFunction.getName` — `org/h2/expression/function/FileFunction.java:142`
- `FileFunction.getValue` — `org/h2/expression/function/FileFunction.java:56`
- `FileFunction.isEverything` — `org/h2/expression/function/FileFunction.java:128`
- `FileFunction.optimize` — `org/h2/expression/function/FileFunction.java:107`

### `Function0_1` — `org/h2/expression/function/Function0_1.java:18`

- `Function0_1.getCost` — `org/h2/expression/function/Function0_1.java:66`
- `Function0_1.getSubexpression` — `org/h2/expression/function/Function0_1.java:80`
- `Function0_1.getSubexpressionCount` — `org/h2/expression/function/Function0_1.java:75`
- `Function0_1.getType` — `org/h2/expression/function/Function0_1.java:35`
- `Function0_1.getUnenclosedSQL` — `org/h2/expression/function/Function0_1.java:88`
- `Function0_1.isEverything` — `org/h2/expression/function/Function0_1.java:61`
- `Function0_1.mapColumns` — `org/h2/expression/function/Function0_1.java:40`
- `Function0_1.setEvaluatable` — `org/h2/expression/function/Function0_1.java:47`
- `Function0_1.updateAggregate` — `org/h2/expression/function/Function0_1.java:54`

### `Function1` — `org/h2/expression/function/Function1.java:14`

- `Function1.getUnenclosedSQL` — `org/h2/expression/function/Function1.java:21`

### `Function1_2` — `org/h2/expression/function/Function1_2.java:18`

- `Function1_2.getUnenclosedSQL` — `org/h2/expression/function/Function1_2.java:58`
- `Function1_2.getValue` — `org/h2/expression/function/Function1_2.java:25`

### `Function2` — `org/h2/expression/function/Function2.java:18`

- `Function2.getUnenclosedSQL` — `org/h2/expression/function/Function2.java:53`
- `Function2.getValue` — `org/h2/expression/function/Function2.java:25`

### `FunctionN` — `org/h2/expression/function/FunctionN.java:18`

- `FunctionN.getUnenclosedSQL` — `org/h2/expression/function/FunctionN.java:73`
- `FunctionN.getValue` — `org/h2/expression/function/FunctionN.java:25`

### `GCDFunction` — `org/h2/expression/function/GCDFunction.java:23`

- `GCDFunction.checkType` — `org/h2/expression/function/GCDFunction.java:152`
- `GCDFunction.getName` — `org/h2/expression/function/GCDFunction.java:174`
- `GCDFunction.getValue` — `org/h2/expression/function/GCDFunction.java:50`
- `GCDFunction.optimize` — `org/h2/expression/function/GCDFunction.java:123`

### `HashFunction` — `org/h2/expression/function/HashFunction.java:30`

- `HashFunction.getName` — `org/h2/expression/function/HashFunction.java:191`
- `HashFunction.getValue` — `org/h2/expression/function/HashFunction.java:59`
- `HashFunction.optimize` — `org/h2/expression/function/HashFunction.java:172`

### `JavaFunction` — `org/h2/expression/function/JavaFunction.java:23`

- `JavaFunction.getCost` — `org/h2/expression/function/JavaFunction.java:122`
- `JavaFunction.getName` — `org/h2/expression/function/JavaFunction.java:93`
- `JavaFunction.getSubexpression` — `org/h2/expression/function/JavaFunction.java:136`
- `JavaFunction.getSubexpressionCount` — `org/h2/expression/function/JavaFunction.java:131`
- `JavaFunction.getType` — `org/h2/expression/function/JavaFunction.java:44`
- `JavaFunction.getUnenclosedSQL` — `org/h2/expression/function/JavaFunction.java:79`
- `JavaFunction.getValue` — `org/h2/expression/function/JavaFunction.java:39`
- `JavaFunction.isEverything` — `org/h2/expression/function/JavaFunction.java:98`
- `JavaFunction.mapColumns` — `org/h2/expression/function/JavaFunction.java:49`
- `JavaFunction.optimize` — `org/h2/expression/function/JavaFunction.java:56`
- `JavaFunction.setEvaluatable` — `org/h2/expression/function/JavaFunction.java:70`
- `JavaFunction.updateAggregate` — `org/h2/expression/function/JavaFunction.java:84`

### `JsonConstructorFunction` — `org/h2/expression/function/JsonConstructorFunction.java:27`

- `JsonConstructorFunction.getFlags` — `org/h2/expression/function/JsonConstructorFunction.java:51`
- `JsonConstructorFunction.getJsonFunctionFlagsSQL` — `org/h2/expression/function/JsonConstructorFunction.java:163`
- `JsonConstructorFunction.getName` — `org/h2/expression/function/JsonConstructorFunction.java:178`
- `JsonConstructorFunction.getUnenclosedSQL` — `org/h2/expression/function/JsonConstructorFunction.java:136`
- `JsonConstructorFunction.getValue` — `org/h2/expression/function/JsonConstructorFunction.java:56`
- `JsonConstructorFunction.optimize` — `org/h2/expression/function/JsonConstructorFunction.java:115`
- `JsonConstructorFunction.setFlags` — `org/h2/expression/function/JsonConstructorFunction.java:46`

### `LengthFunction` — `org/h2/expression/function/LengthFunction.java:20`

- `LengthFunction.getName` — `org/h2/expression/function/LengthFunction.java:92`
- `LengthFunction.getValue` — `org/h2/expression/function/LengthFunction.java:49`
- `LengthFunction.optimize` — `org/h2/expression/function/LengthFunction.java:82`

### `MathFunction` — `org/h2/expression/function/MathFunction.java:31`

- `MathFunction.getName` — `org/h2/expression/function/MathFunction.java:400`
- `MathFunction.getValue` — `org/h2/expression/function/MathFunction.java:87`
- `MathFunction.optimize` — `org/h2/expression/function/MathFunction.java:216`

### `MathFunction1` — `org/h2/expression/function/MathFunction1.java:21`

- `MathFunction1.getName` — `org/h2/expression/function/MathFunction1.java:214`
- `MathFunction1.getValue` — `org/h2/expression/function/MathFunction1.java:126`
- `MathFunction1.optimize` — `org/h2/expression/function/MathFunction1.java:204`

### `MathFunction2` — `org/h2/expression/function/MathFunction2.java:19`

- `MathFunction2.getName` — `org/h2/expression/function/MathFunction2.java:96`
- `MathFunction2.getValue` — `org/h2/expression/function/MathFunction2.java:48`
- `MathFunction2.optimize` — `org/h2/expression/function/MathFunction2.java:85`

### `NamedExpression` — `org/h2/expression/function/NamedExpression.java:11`

- `NamedExpression.getName` — `org/h2/expression/function/NamedExpression.java:18`

### `NullIfFunction` — `org/h2/expression/function/NullIfFunction.java:18`

- `NullIfFunction.getName` — `org/h2/expression/function/NullIfFunction.java:46`
- `NullIfFunction.getValue` — `org/h2/expression/function/NullIfFunction.java:25`
- `NullIfFunction.optimize` — `org/h2/expression/function/NullIfFunction.java:34`

### `RandFunction` — `org/h2/expression/function/RandFunction.java:25`

- `RandFunction.getName` — `org/h2/expression/function/RandFunction.java:120`
- `RandFunction.getValue` — `org/h2/expression/function/RandFunction.java:54`
- `RandFunction.isEverything` — `org/h2/expression/function/RandFunction.java:111`
- `RandFunction.optimize` — `org/h2/expression/function/RandFunction.java:86`

### `RegexpFunction` — `org/h2/expression/function/RegexpFunction.java:28`

- `RegexpFunction.getName` — `org/h2/expression/function/RegexpFunction.java:266`
- `RegexpFunction.getValue` — `org/h2/expression/function/RegexpFunction.java:57`
- `RegexpFunction.optimize` — `org/h2/expression/function/RegexpFunction.java:233`

### `SessionControlFunction` — `org/h2/expression/function/SessionControlFunction.java:21`

- `SessionControlFunction.getName` — `org/h2/expression/function/SessionControlFunction.java:96`
- `SessionControlFunction.getValue` — `org/h2/expression/function/SessionControlFunction.java:45`
- `SessionControlFunction.isEverything` — `org/h2/expression/function/SessionControlFunction.java:85`
- `SessionControlFunction.optimize` — `org/h2/expression/function/SessionControlFunction.java:77`

### `SetFunction` — `org/h2/expression/function/SetFunction.java:19`

- `SetFunction.getName` — `org/h2/expression/function/SetFunction.java:45`
- `SetFunction.getValue` — `org/h2/expression/function/SetFunction.java:26`
- `SetFunction.isEverything` — `org/h2/expression/function/SetFunction.java:50`
- `SetFunction.optimize` — `org/h2/expression/function/SetFunction.java:34`

### `SignalFunction` — `org/h2/expression/function/SignalFunction.java:19`

- `SignalFunction.getName` — `org/h2/expression/function/SignalFunction.java:45`
- `SignalFunction.getValue` — `org/h2/expression/function/SignalFunction.java:28`
- `SignalFunction.optimize` — `org/h2/expression/function/SignalFunction.java:37`

### `SoundexFunction` — `org/h2/expression/function/SoundexFunction.java:22`

- `SoundexFunction.getName` — `org/h2/expression/function/SoundexFunction.java:124`
- `SoundexFunction.getValue` — `org/h2/expression/function/SoundexFunction.java:50`
- `SoundexFunction.optimize` — `org/h2/expression/function/SoundexFunction.java:102`

### `StringFunction` — `org/h2/expression/function/StringFunction.java:23`

- `StringFunction.getName` — `org/h2/expression/function/StringFunction.java:240`
- `StringFunction.getValue` — `org/h2/expression/function/StringFunction.java:77`
- `StringFunction.optimize` — `org/h2/expression/function/StringFunction.java:217`

### `StringFunction1` — `org/h2/expression/function/StringFunction1.java:30`

- `StringFunction1.getName` — `org/h2/expression/function/StringFunction1.java:279`
- `StringFunction1.getValue` — `org/h2/expression/function/StringFunction1.java:109`
- `StringFunction1.optimize` — `org/h2/expression/function/StringFunction1.java:206`

### `StringFunction2` — `org/h2/expression/function/StringFunction2.java:19`

- `StringFunction2.getName` — `org/h2/expression/function/StringFunction2.java:104`
- `StringFunction2.getValue` — `org/h2/expression/function/StringFunction2.java:48`
- `StringFunction2.optimize` — `org/h2/expression/function/StringFunction2.java:83`

### `SubstringFunction` — `org/h2/expression/function/SubstringFunction.java:25`

- `SubstringFunction.getName` — `org/h2/expression/function/SubstringFunction.java:122`
- `SubstringFunction.getUnenclosedSQL` — `org/h2/expression/function/SubstringFunction.java:112`
- `SubstringFunction.getValue` — `org/h2/expression/function/SubstringFunction.java:32`
- `SubstringFunction.optimize` — `org/h2/expression/function/SubstringFunction.java:80`

### `SysInfoFunction` — `org/h2/expression/function/SysInfoFunction.java:25`

- `SysInfoFunction.getCost` — `org/h2/expression/function/SysInfoFunction.java:167`
- `SysInfoFunction.getName` — `org/h2/expression/function/SysInfoFunction.java:90`
- `SysInfoFunction.getType` — `org/h2/expression/function/SysInfoFunction.java:162`
- `SysInfoFunction.getUnenclosedSQL` — `org/h2/expression/function/SysInfoFunction.java:148`
- `SysInfoFunction.getValue` — `org/h2/expression/function/SysInfoFunction.java:104`
- `SysInfoFunction.isEverything` — `org/h2/expression/function/SysInfoFunction.java:153`

### `TableInfoFunction` — `org/h2/expression/function/TableInfoFunction.java:26`

- `TableInfoFunction.getName` — `org/h2/expression/function/TableInfoFunction.java:103`
- `TableInfoFunction.getValue` — `org/h2/expression/function/TableInfoFunction.java:50`
- `TableInfoFunction.isEverything` — `org/h2/expression/function/TableInfoFunction.java:94`
- `TableInfoFunction.optimize` — `org/h2/expression/function/TableInfoFunction.java:75`

### `ToCharFunction` — `org/h2/expression/function/ToCharFunction.java:37`

- `ToCharFunction.apply` — `org/h2/expression/function/ToCharFunction.java:1091`
- `ToCharFunction.clearNames` — `org/h2/expression/function/ToCharFunction.java:555`
- `ToCharFunction.getDateNames` — `org/h2/expression/function/ToCharFunction.java:527`
- `ToCharFunction.getName` — `org/h2/expression/function/ToCharFunction.java:1154`
- `ToCharFunction.getValue` — `org/h2/expression/function/ToCharFunction.java:1116`
- `ToCharFunction.optimize` — `org/h2/expression/function/ToCharFunction.java:1144`
- `ToCharFunction.toChar` — `org/h2/expression/function/ToCharFunction.java:156`
- `ToCharFunction.toCharDateTime` — `org/h2/expression/function/ToCharFunction.java:729`

### `TrimFunction` — `org/h2/expression/function/TrimFunction.java:19`

- `TrimFunction.getName` — `org/h2/expression/function/TrimFunction.java:95`
- `TrimFunction.getUnenclosedSQL` — `org/h2/expression/function/TrimFunction.java:63`
- `TrimFunction.getValue` — `org/h2/expression/function/TrimFunction.java:44`
- `TrimFunction.optimize` — `org/h2/expression/function/TrimFunction.java:50`

### `TruncateValueFunction` — `org/h2/expression/function/TruncateValueFunction.java:26`

- `TruncateValueFunction.getName` — `org/h2/expression/function/TruncateValueFunction.java:101`
- `TruncateValueFunction.getValue` — `org/h2/expression/function/TruncateValueFunction.java:33`
- `TruncateValueFunction.optimize` — `org/h2/expression/function/TruncateValueFunction.java:91`

### `XMLFunction` — `org/h2/expression/function/XMLFunction.java:22`

- `XMLFunction.getName` — `org/h2/expression/function/XMLFunction.java:157`
- `XMLFunction.getValue` — `org/h2/expression/function/XMLFunction.java:66`
- `XMLFunction.optimize` — `org/h2/expression/function/XMLFunction.java:120`

## org.h2.expression.function.table

### `ArrayTableFunction` — `org/h2/expression/function/table/ArrayTableFunction.java:30`

- `ArrayTableFunction.getFunctionType` — `org/h2/expression/function/table/ArrayTableFunction.java:191`
- `ArrayTableFunction.getName` — `org/h2/expression/function/table/ArrayTableFunction.java:182`
- `ArrayTableFunction.getSQL` — `org/h2/expression/function/table/ArrayTableFunction.java:74`
- `ArrayTableFunction.getValue` — `org/h2/expression/function/table/ArrayTableFunction.java:61`
- `ArrayTableFunction.getValueTemplate` — `org/h2/expression/function/table/ArrayTableFunction.java:95`
- `ArrayTableFunction.isDeterministic` — `org/h2/expression/function/table/ArrayTableFunction.java:187`
- `ArrayTableFunction.optimize` — `org/h2/expression/function/table/ArrayTableFunction.java:66`
- `ArrayTableFunction.setColumns` — `org/h2/expression/function/table/ArrayTableFunction.java:99`

### `CSVReadFunction` — `org/h2/expression/function/table/CSVReadFunction.java:24`

- `CSVReadFunction.getName` — `org/h2/expression/function/table/CSVReadFunction.java:110`
- `CSVReadFunction.getValue` — `org/h2/expression/function/table/CSVReadFunction.java:31`
- `CSVReadFunction.getValueTemplate` — `org/h2/expression/function/table/CSVReadFunction.java:73`
- `CSVReadFunction.isDeterministic` — `org/h2/expression/function/table/CSVReadFunction.java:115`
- `CSVReadFunction.optimize` — `org/h2/expression/function/table/CSVReadFunction.java:64`

### `JavaTableFunction` — `org/h2/expression/function/table/JavaTableFunction.java:18`

- `JavaTableFunction.getName` — `org/h2/expression/function/table/JavaTableFunction.java:54`
- `JavaTableFunction.getSQL` — `org/h2/expression/function/table/JavaTableFunction.java:48`
- `JavaTableFunction.getValue` — `org/h2/expression/function/table/JavaTableFunction.java:33`
- `JavaTableFunction.getValueTemplate` — `org/h2/expression/function/table/JavaTableFunction.java:38`
- `JavaTableFunction.isDeterministic` — `org/h2/expression/function/table/JavaTableFunction.java:59`
- `JavaTableFunction.optimize` — `org/h2/expression/function/table/JavaTableFunction.java:43`

### `LinkSchemaFunction` — `org/h2/expression/function/table/LinkSchemaFunction.java:27`

- `LinkSchemaFunction.getName` — `org/h2/expression/function/table/LinkSchemaFunction.java:117`
- `LinkSchemaFunction.getValue` — `org/h2/expression/function/table/LinkSchemaFunction.java:34`
- `LinkSchemaFunction.getValueTemplate` — `org/h2/expression/function/table/LinkSchemaFunction.java:109`
- `LinkSchemaFunction.isDeterministic` — `org/h2/expression/function/table/LinkSchemaFunction.java:122`
- `LinkSchemaFunction.optimize` — `org/h2/expression/function/table/LinkSchemaFunction.java:100`

### `TableFunction` — `org/h2/expression/function/table/TableFunction.java:21`

- `TableFunction.addParameter` — `org/h2/expression/function/table/TableFunction.java:32`
- `TableFunction.doneWithParameters` — `org/h2/expression/function/table/TableFunction.java:41`
- `TableFunction.getSQL` — `org/h2/expression/function/table/TableFunction.java:86`
- `TableFunction.getValue` — `org/h2/expression/function/table/TableFunction.java:54`
- `TableFunction.getValueTemplate` — `org/h2/expression/function/table/TableFunction.java:63`
- `TableFunction.isDeterministic` — `org/h2/expression/function/table/TableFunction.java:83`
- `TableFunction.optimize` — `org/h2/expression/function/table/TableFunction.java:71`

## org.h2.fulltext

### `FullText` — `org/h2/fulltext/FullText.java:46`

- `FullText.close` — `org/h2/fulltext/FullText.java:987`
- `FullText.closeAll` — `org/h2/fulltext/FullText.java:1152`
- `FullText.createIndex` — `org/h2/fulltext/FullText.java:171`
- `FullText.dropAll` — `org/h2/fulltext/FullText.java:261`
- `FullText.dropIndex` — `org/h2/fulltext/FullText.java:218`
- `FullText.fire` — `org/h2/fulltext/FullText.java:964`
- `FullText.init` — `org/h2/fulltext/FullText.java:108`
- `FullText.reindex` — `org/h2/fulltext/FullText.java:191`
- `FullText.remove` — `org/h2/fulltext/FullText.java:995`
- `FullText.search` — `org/h2/fulltext/FullText.java:289`
- `FullText.searchData` — `org/h2/fulltext/FullText.java:321`
- `FullText.setIgnoreList` — `org/h2/fulltext/FullText.java:340`
- `FullText.setWhitespaceChars` — `org/h2/fulltext/FullText.java:366`

### `FullTextLucene` — `org/h2/fulltext/FullTextLucene.java:64`

- `FullTextLucene.close` — `org/h2/fulltext/FullTextLucene.java:636`
- `FullTextLucene.commit` — `org/h2/fulltext/FullTextLucene.java:792`
- `FullTextLucene.createIndex` — `org/h2/fulltext/FullTextLucene.java:152`
- `FullTextLucene.dropAll` — `org/h2/fulltext/FullTextLucene.java:215`
- `FullTextLucene.dropIndex` — `org/h2/fulltext/FullTextLucene.java:174`
- `FullTextLucene.fire` — `org/h2/fulltext/FullTextLucene.java:613`
- `FullTextLucene.init` — `org/h2/fulltext/FullTextLucene.java:126`
- `FullTextLucene.reindex` — `org/h2/fulltext/FullTextLucene.java:195`
- `FullTextLucene.search` — `org/h2/fulltext/FullTextLucene.java:238`
- `FullTextLucene.searchData` — `org/h2/fulltext/FullTextLucene.java:264`

### `IndexInfo` — `org/h2/fulltext/IndexInfo.java:11`


## org.h2.index

### `Cursor` — `org/h2/index/Cursor.java:20`

- `Cursor.get` — `org/h2/index/Cursor.java:28`
- `Cursor.getSearchRow` — `org/h2/index/Cursor.java:36`
- `Cursor.next` — `org/h2/index/Cursor.java:43`
- `Cursor.previous` — `org/h2/index/Cursor.java:51`

### `DualIndex` — `org/h2/index/DualIndex.java:21`

- `DualIndex.canGetFirstOrLast` — `org/h2/index/DualIndex.java:44`
- `DualIndex.find` — `org/h2/index/DualIndex.java:28`
- `DualIndex.findFirstOrLast` — `org/h2/index/DualIndex.java:49`
- `DualIndex.getCost` — `org/h2/index/DualIndex.java:33`
- `DualIndex.getCreateSQL` — `org/h2/index/DualIndex.java:39`
- `DualIndex.getPlanSQL` — `org/h2/index/DualIndex.java:54`

### `Index` — `org/h2/index/Index.java:40`

- `Index.add` — `org/h2/index/Index.java:210`
- `Index.areRowsEquivalent` — `org/h2/index/Index.java:379`
- `Index.canFindNext` — `org/h2/index/Index.java:302`
- `Index.canGetColumnValue` — `org/h2/index/Index.java:460`
- `Index.canGetFirstOrLast` — `org/h2/index/Index.java:293`
- `Index.canScan` — `org/h2/index/Index.java:549`
- `Index.close` — `org/h2/index/Index.java:202`
- `Index.compareRows` — `org/h2/index/Index.java:404`
- `Index.find` — `org/h2/index/Index.java:253`
- `Index.findFirstOrLast` — `org/h2/index/Index.java:332`
- `Index.findNext` — `org/h2/index/Index.java:319`
- `Index.getColumnIndex` — `org/h2/index/Index.java:445`
- `Index.getColumns` — `org/h2/index/Index.java:491`
- `Index.getCost` — `org/h2/index/Index.java:270`
- `Index.getCreateSQL` — `org/h2/index/Index.java:184`
- `Index.getCreateSQLForCopy` — `org/h2/index/Index.java:150`
- `Index.getDiskSpaceUsed` — `org/h2/index/Index.java:368`
- `Index.getIndexColumns` — `org/h2/index/Index.java:482`
- `Index.getIndexType` — `org/h2/index/Index.java:511`
- `Index.getPlanSQL` — `org/h2/index/Index.java:193`
- `Index.getRow` — `org/h2/index/Index.java:531`
- `Index.getRowCount` — `org/h2/index/Index.java:350`
- `Index.getRowCountApproximation` — `org/h2/index/Index.java:358`
- `Index.getRowFactory` — `org/h2/index/Index.java:835`

### `IndexCondition` — `org/h2/index/IndexCondition.java:43`

- `IndexCondition.cloneWithIndexColumns` — `org/h2/index/IndexCondition.java:559`
- `IndexCondition.get` — `org/h2/index/IndexCondition.java:122`
- `IndexCondition.getColumn` — `org/h2/index/IndexCondition.java:472`
- `IndexCondition.getColumns` — `org/h2/index/IndexCondition.java:485`
- `IndexCondition.getCompareType` — `org/h2/index/IndexCondition.java:462`
- `IndexCondition.getCompoundInList` — `org/h2/index/IndexCondition.java:144`
- `IndexCondition.getCurrentResult` — `org/h2/index/IndexCondition.java:269`
- `IndexCondition.getCurrentValue` — `org/h2/index/IndexCondition.java:177`
- `IndexCondition.getCurrentValueList` — `org/h2/index/IndexCondition.java:211`
- `IndexCondition.getExpression` — `org/h2/index/IndexCondition.java:506`
- `IndexCondition.getExpressionList` — `org/h2/index/IndexCondition.java:515`
- `IndexCondition.getExpressionQuery` — `org/h2/index/IndexCondition.java:524`
- `IndexCondition.getInArray` — `org/h2/index/IndexCondition.java:155`
- `IndexCondition.getInList` — `org/h2/index/IndexCondition.java:133`
- `IndexCondition.getInQuery` — `org/h2/index/IndexCondition.java:166`
- `IndexCondition.getMask` — `org/h2/index/IndexCondition.java:357`
- `IndexCondition.getSQL` — `org/h2/index/IndexCondition.java:280`
- `IndexCondition.isAlwaysFalse` — `org/h2/index/IndexCondition.java:407`
- `IndexCondition.isCompoundColumns` — `org/h2/index/IndexCondition.java:497`
- `IndexCondition.isEnd` — `org/h2/index/IndexCondition.java:435`
- `IndexCondition.isEvaluatable` — `org/h2/index/IndexCondition.java:533`
- `IndexCondition.isSpatialIntersects` — `org/h2/index/IndexCondition.java:453`
- `IndexCondition.isStart` — `org/h2/index/IndexCondition.java:417`
- `IndexCondition.toString` — `org/h2/index/IndexCondition.java:623`

### `IndexCursor` — `org/h2/index/IndexCursor.java:33`

- `IndexCursor.canUseIndexForIn` — `org/h2/index/IndexCursor.java:318`
- `IndexCursor.find` — `org/h2/index/IndexCursor.java:289`
- `IndexCursor.get` — `org/h2/index/IndexCursor.java:411`
- `IndexCursor.getEnd` — `org/h2/index/IndexCursor.java:406`
- `IndexCursor.getInColumnPosition` — `org/h2/index/IndexCursor.java:237`
- `IndexCursor.getSearchRow` — `org/h2/index/IndexCursor.java:419`
- `IndexCursor.getStart` — `org/h2/index/IndexCursor.java:397`
- `IndexCursor.isAlwaysFalse` — `org/h2/index/IndexCursor.java:388`
- `IndexCursor.isReverse` — `org/h2/index/IndexCursor.java:61`
- `IndexCursor.next` — `org/h2/index/IndexCursor.java:424`
- `IndexCursor.prepare` — `org/h2/index/IndexCursor.java:88`
- `IndexCursor.previous` — `org/h2/index/IndexCursor.java:489`
- `IndexCursor.setIndex` — `org/h2/index/IndexCursor.java:65`

### `IndexSort` — `org/h2/index/IndexSort.java:11`

- `IndexSort.compareTo` — `org/h2/index/IndexSort.java:90`
- `IndexSort.getIndex` — `org/h2/index/IndexSort.java:66`
- `IndexSort.getSortedColumns` — `org/h2/index/IndexSort.java:76`
- `IndexSort.isReverse` — `org/h2/index/IndexSort.java:85`

### `IndexType` — `org/h2/index/IndexType.java:15`

- `IndexType.createNonUnique` — `org/h2/index/IndexType.java:62`
- `IndexType.createPrimaryKey` — `org/h2/index/IndexType.java:28`
- `IndexType.createScan` — `org/h2/index/IndexType.java:89`
- `IndexType.createUnique` — `org/h2/index/IndexType.java:45`
- `IndexType.getBelongsToConstraint` — `org/h2/index/IndexType.java:111`
- `IndexType.getEffectiveNullsDistinct` — `org/h2/index/IndexType.java:217`
- `IndexType.getNullsDistinct` — `org/h2/index/IndexType.java:206`
- `IndexType.getSQL` — `org/h2/index/IndexType.java:166`
- `IndexType.isHash` — `org/h2/index/IndexType.java:120`
- `IndexType.isPersistent` — `org/h2/index/IndexType.java:138`
- `IndexType.isPrimaryKey` — `org/h2/index/IndexType.java:147`
- `IndexType.isScan` — `org/h2/index/IndexType.java:196`
- `IndexType.isSpatial` — `org/h2/index/IndexType.java:129`
- `IndexType.isUnique` — `org/h2/index/IndexType.java:156`
- `IndexType.setBelongsToConstraint` — `org/h2/index/IndexType.java:101`

### `LinkedCursor` — `org/h2/index/LinkedCursor.java:21`

- `LinkedCursor.get` — `org/h2/index/LinkedCursor.java:40`
- `LinkedCursor.getSearchRow` — `org/h2/index/LinkedCursor.java:45`
- `LinkedCursor.next` — `org/h2/index/LinkedCursor.java:50`
- `LinkedCursor.previous` — `org/h2/index/LinkedCursor.java:71`

### `LinkedIndex` — `org/h2/index/LinkedIndex.java:32`

- `LinkedIndex.add` — `org/h2/index/LinkedIndex.java:61`
- `LinkedIndex.checkRename` — `org/h2/index/LinkedIndex.java:199`
- `LinkedIndex.close` — `org/h2/index/LinkedIndex.java:52`
- `LinkedIndex.find` — `org/h2/index/LinkedIndex.java:90`
- `LinkedIndex.getCost` — `org/h2/index/LinkedIndex.java:181`
- `LinkedIndex.getCreateSQL` — `org/h2/index/LinkedIndex.java:47`
- `LinkedIndex.getRowCount` — `org/h2/index/LinkedIndex.java:288`
- `LinkedIndex.getRowCountApproximation` — `org/h2/index/LinkedIndex.java:293`
- `LinkedIndex.needRebuild` — `org/h2/index/LinkedIndex.java:204`
- `LinkedIndex.remove` — `org/h2/index/LinkedIndex.java:189`
- `LinkedIndex.truncate` — `org/h2/index/LinkedIndex.java:194`
- `LinkedIndex.update` — `org/h2/index/LinkedIndex.java:247`

### `MetaCursor` — `org/h2/index/MetaCursor.java:17`

- `MetaCursor.get` — `org/h2/index/MetaCursor.java:28`
- `MetaCursor.getSearchRow` — `org/h2/index/MetaCursor.java:33`
- `MetaCursor.next` — `org/h2/index/MetaCursor.java:38`
- `MetaCursor.previous` — `org/h2/index/MetaCursor.java:44`

### `MetaIndex` — `org/h2/index/MetaIndex.java:24`

- `MetaIndex.add` — `org/h2/index/MetaIndex.java:57`
- `MetaIndex.checkRename` — `org/h2/index/MetaIndex.java:117`
- `MetaIndex.close` — `org/h2/index/MetaIndex.java:52`
- `MetaIndex.find` — `org/h2/index/MetaIndex.java:67`
- `MetaIndex.getColumnIndex` — `org/h2/index/MetaIndex.java:100`
- `MetaIndex.getCost` — `org/h2/index/MetaIndex.java:74`
- `MetaIndex.getCreateSQL` — `org/h2/index/MetaIndex.java:127`
- `MetaIndex.getDiskSpaceUsed` — `org/h2/index/MetaIndex.java:142`
- `MetaIndex.getPlanSQL` — `org/h2/index/MetaIndex.java:147`
- `MetaIndex.getRowCount` — `org/h2/index/MetaIndex.java:132`
- `MetaIndex.getRowCountApproximation` — `org/h2/index/MetaIndex.java:137`
- `MetaIndex.isFirstColumn` — `org/h2/index/MetaIndex.java:109`
- `MetaIndex.needRebuild` — `org/h2/index/MetaIndex.java:122`
- `MetaIndex.remove` — `org/h2/index/MetaIndex.java:62`
- `MetaIndex.truncate` — `org/h2/index/MetaIndex.java:90`

### `QueryExpressionCursor` — `org/h2/index/QueryExpressionCursor.java:19`

- `QueryExpressionCursor.get` — `org/h2/index/QueryExpressionCursor.java:36`
- `QueryExpressionCursor.getSearchRow` — `org/h2/index/QueryExpressionCursor.java:41`
- `QueryExpressionCursor.next` — `org/h2/index/QueryExpressionCursor.java:46`
- `QueryExpressionCursor.previous` — `org/h2/index/QueryExpressionCursor.java:82`

### `QueryExpressionIndex` — `org/h2/index/QueryExpressionIndex.java:21`

- `QueryExpressionIndex.add` — `org/h2/index/QueryExpressionIndex.java:53`
- `QueryExpressionIndex.checkRename` — `org/h2/index/QueryExpressionIndex.java:73`
- `QueryExpressionIndex.close` — `org/h2/index/QueryExpressionIndex.java:48`
- `QueryExpressionIndex.getPlanSQL` — `org/h2/index/QueryExpressionIndex.java:39`
- `QueryExpressionIndex.getQuery` — `org/h2/index/QueryExpressionIndex.java:43`
- `QueryExpressionIndex.getRowCount` — `org/h2/index/QueryExpressionIndex.java:83`
- `QueryExpressionIndex.getRowCountApproximation` — `org/h2/index/QueryExpressionIndex.java:88`
- `QueryExpressionIndex.isExpired` — `org/h2/index/QueryExpressionIndex.java:36`
- `QueryExpressionIndex.needRebuild` — `org/h2/index/QueryExpressionIndex.java:78`
- `QueryExpressionIndex.remove` — `org/h2/index/QueryExpressionIndex.java:58`
- `QueryExpressionIndex.truncate` — `org/h2/index/QueryExpressionIndex.java:68`

### `RangeIndex` — `org/h2/index/RangeIndex.java:25`

- `RangeIndex.canGetFirstOrLast` — `org/h2/index/RangeIndex.java:87`
- `RangeIndex.find` — `org/h2/index/RangeIndex.java:35`
- `RangeIndex.findFirstOrLast` — `org/h2/index/RangeIndex.java:92`
- `RangeIndex.getCost` — `org/h2/index/RangeIndex.java:75`
- `RangeIndex.getCreateSQL` — `org/h2/index/RangeIndex.java:82`
- `RangeIndex.getPlanSQL` — `org/h2/index/RangeIndex.java:105`

### `RecursiveIndex` — `org/h2/index/RecursiveIndex.java:30`

- `RecursiveIndex.find` — `org/h2/index/RecursiveIndex.java:64`
- `RecursiveIndex.getCost` — `org/h2/index/RecursiveIndex.java:58`
- `RecursiveIndex.isExpired` — `org/h2/index/RecursiveIndex.java:53`

### `RegularQueryExpressionIndex` — `org/h2/index/RegularQueryExpressionIndex.java:28`

- `RegularQueryExpressionIndex.find` — `org/h2/index/RegularQueryExpressionIndex.java:161`
- `RegularQueryExpressionIndex.findByGeometry` — `org/h2/index/RegularQueryExpressionIndex.java:166`
- `RegularQueryExpressionIndex.getCost` — `org/h2/index/RegularQueryExpressionIndex.java:155`
- `RegularQueryExpressionIndex.isExpired` — `org/h2/index/RegularQueryExpressionIndex.java:149`

### `SingleRowCursor` — `org/h2/index/SingleRowCursor.java:15`

- `SingleRowCursor.get` — `org/h2/index/SingleRowCursor.java:35`
- `SingleRowCursor.getSearchRow` — `org/h2/index/SingleRowCursor.java:40`
- `SingleRowCursor.next` — `org/h2/index/SingleRowCursor.java:45`
- `SingleRowCursor.previous` — `org/h2/index/SingleRowCursor.java:55`

### `SpatialIndex` — `org/h2/index/SpatialIndex.java:15`

- `SpatialIndex.findByGeometry` — `org/h2/index/SpatialIndex.java:29`

### `VirtualConstructedTableIndex` — `org/h2/index/VirtualConstructedTableIndex.java:22`

- `VirtualConstructedTableIndex.canScan` — `org/h2/index/VirtualConstructedTableIndex.java:63`
- `VirtualConstructedTableIndex.find` — `org/h2/index/VirtualConstructedTableIndex.java:37`
- `VirtualConstructedTableIndex.getCost` — `org/h2/index/VirtualConstructedTableIndex.java:43`
- `VirtualConstructedTableIndex.getPlanSQL` — `org/h2/index/VirtualConstructedTableIndex.java:58`
- `VirtualConstructedTableIndex.isFindUsingFullTableScan` — `org/h2/index/VirtualConstructedTableIndex.java:32`

### `VirtualTableIndex` — `org/h2/index/VirtualTableIndex.java:17`

- `VirtualTableIndex.add` — `org/h2/index/VirtualTableIndex.java:29`
- `VirtualTableIndex.checkRename` — `org/h2/index/VirtualTableIndex.java:54`
- `VirtualTableIndex.close` — `org/h2/index/VirtualTableIndex.java:24`
- `VirtualTableIndex.getRowCount` — `org/h2/index/VirtualTableIndex.java:59`
- `VirtualTableIndex.getRowCountApproximation` — `org/h2/index/VirtualTableIndex.java:64`
- `VirtualTableIndex.needRebuild` — `org/h2/index/VirtualTableIndex.java:49`
- `VirtualTableIndex.remove` — `org/h2/index/VirtualTableIndex.java:34`
- `VirtualTableIndex.truncate` — `org/h2/index/VirtualTableIndex.java:44`

## org.h2.jdbc

### `JdbcArray` — `org/h2/jdbc/JdbcArray.java:27`

- `JdbcArray.free` — `org/h2/jdbc/JdbcArray.java:255`
- `JdbcArray.getArray` — `org/h2/jdbc/JdbcArray.java:51`
- `JdbcArray.getBaseType` — `org/h2/jdbc/JdbcArray.java:135`
- `JdbcArray.getBaseTypeName` — `org/h2/jdbc/JdbcArray.java:152`
- `JdbcArray.getResultSet` — `org/h2/jdbc/JdbcArray.java:170`
- `JdbcArray.toString` — `org/h2/jdbc/JdbcArray.java:309`

### `JdbcBatchUpdateException` — `org/h2/jdbc/JdbcBatchUpdateException.java:16`

- `JdbcBatchUpdateException.printStackTrace` — `org/h2/jdbc/JdbcBatchUpdateException.java:44`

### `JdbcBlob` — `org/h2/jdbc/JdbcBlob.java:28`

- `JdbcBlob.call` — `org/h2/jdbc/JdbcBlob.java:185`
- `JdbcBlob.getBinaryStream` — `org/h2/jdbc/JdbcBlob.java:158`
- `JdbcBlob.getBytes` — `org/h2/jdbc/JdbcBlob.java:81`
- `JdbcBlob.length` — `org/h2/jdbc/JdbcBlob.java:47`
- `JdbcBlob.position` — `org/h2/jdbc/JdbcBlob.java:206`
- `JdbcBlob.setBinaryStream` — `org/h2/jdbc/JdbcBlob.java:173`
- `JdbcBlob.setBytes` — `org/h2/jdbc/JdbcBlob.java:108`
- `JdbcBlob.truncate` — `org/h2/jdbc/JdbcBlob.java:69`

### `JdbcCallableStatement` — `org/h2/jdbc/JdbcCallableStatement.java:61`

- `JdbcCallableStatement.executeLargeUpdate` — `org/h2/jdbc/JdbcCallableStatement.java:119`
- `JdbcCallableStatement.executeUpdate` — `org/h2/jdbc/JdbcCallableStatement.java:89`
- `JdbcCallableStatement.getArray` — `org/h2/jdbc/JdbcCallableStatement.java:512`
- `JdbcCallableStatement.getBigDecimal` — `org/h2/jdbc/JdbcCallableStatement.java:351`
- `JdbcCallableStatement.getBlob` — `org/h2/jdbc/JdbcCallableStatement.java:484`
- `JdbcCallableStatement.getBoolean` — `org/h2/jdbc/JdbcCallableStatement.java:249`
- `JdbcCallableStatement.getByte` — `org/h2/jdbc/JdbcCallableStatement.java:263`
- `JdbcCallableStatement.getBytes` — `org/h2/jdbc/JdbcCallableStatement.java:366`
- `JdbcCallableStatement.getCharacterStream` — `org/h2/jdbc/JdbcCallableStatement.java:1042`
- `JdbcCallableStatement.getClob` — `org/h2/jdbc/JdbcCallableStatement.java:498`
- `JdbcCallableStatement.getDate` — `org/h2/jdbc/JdbcCallableStatement.java:385`
- `JdbcCallableStatement.getDouble` — `org/h2/jdbc/JdbcCallableStatement.java:333`
- `JdbcCallableStatement.getFloat` — `org/h2/jdbc/JdbcCallableStatement.java:319`
- `JdbcCallableStatement.getInt` — `org/h2/jdbc/JdbcCallableStatement.java:291`
- `JdbcCallableStatement.getLong` — `org/h2/jdbc/JdbcCallableStatement.java:305`
- `JdbcCallableStatement.getNCharacterStream` — `org/h2/jdbc/JdbcCallableStatement.java:1013`
- `JdbcCallableStatement.getNClob` — `org/h2/jdbc/JdbcCallableStatement.java:932`
- `JdbcCallableStatement.getNString` — `org/h2/jdbc/JdbcCallableStatement.java:986`
- `JdbcCallableStatement.getObject` — `org/h2/jdbc/JdbcCallableStatement.java:438`
- `JdbcCallableStatement.getRef` — `org/h2/jdbc/JdbcCallableStatement.java:471`
- `JdbcCallableStatement.getRowId` — `org/h2/jdbc/JdbcCallableStatement.java:909`
- `JdbcCallableStatement.getSQLXML` — `org/h2/jdbc/JdbcCallableStatement.java:959`
- `JdbcCallableStatement.getShort` — `org/h2/jdbc/JdbcCallableStatement.java:277`
- `JdbcCallableStatement.getString` — `org/h2/jdbc/JdbcCallableStatement.java:235`

### `JdbcClob` — `org/h2/jdbc/JdbcClob.java:28`

- `JdbcClob.getAsciiStream` — `org/h2/jdbc/JdbcClob.java:77`
- `JdbcClob.getCharacterStream` — `org/h2/jdbc/JdbcClob.java:97`
- `JdbcClob.getSubString` — `org/h2/jdbc/JdbcClob.java:136`
- `JdbcClob.length` — `org/h2/jdbc/JdbcClob.java:47`
- `JdbcClob.position` — `org/h2/jdbc/JdbcClob.java:224`
- `JdbcClob.setAsciiStream` — `org/h2/jdbc/JdbcClob.java:92`
- `JdbcClob.setCharacterStream` — `org/h2/jdbc/JdbcClob.java:112`
- `JdbcClob.setString` — `org/h2/jdbc/JdbcClob.java:171`
- `JdbcClob.truncate` — `org/h2/jdbc/JdbcClob.java:67`

### `JdbcConnection` — `org/h2/jdbc/JdbcConnection.java:72`

- `JdbcConnection.abort` — `org/h2/jdbc/JdbcConnection.java:1832`
- `JdbcConnection.clearWarnings` — `org/h2/jdbc/JdbcConnection.java:655`
- `JdbcConnection.close` — `org/h2/jdbc/JdbcConnection.java:355`
- `JdbcConnection.commit` — `org/h2/jdbc/JdbcConnection.java:480`
- `JdbcConnection.createArrayOf` — `org/h2/jdbc/JdbcConnection.java:1521`
- `JdbcConnection.createBlob` — `org/h2/jdbc/JdbcConnection.java:1468`
- `JdbcConnection.createClob` — `org/h2/jdbc/JdbcConnection.java:1451`
- `JdbcConnection.createNClob` — `org/h2/jdbc/JdbcConnection.java:1485`
- `JdbcConnection.createSQLXML` — `org/h2/jdbc/JdbcConnection.java:1502`
- `JdbcConnection.createStatement` — `org/h2/jdbc/JdbcConnection.java:229`
- `JdbcConnection.createStruct` — `org/h2/jdbc/JdbcConnection.java:1538`
- `JdbcConnection.currentTimeZone` — `org/h2/jdbc/JdbcConnection.java:1903`
- `JdbcConnection.currentTimestamp` — `org/h2/jdbc/JdbcConnection.java:1894`
- `JdbcConnection.getAutoCommit` — `org/h2/jdbc/JdbcConnection.java:460`
- `JdbcConnection.getCatalog` — `org/h2/jdbc/JdbcConnection.java:618`
- `JdbcConnection.getClientInfo` — `org/h2/jdbc/JdbcConnection.java:1678`
- `JdbcConnection.getHoldability` — `org/h2/jdbc/JdbcConnection.java:812`
- `JdbcConnection.getJavaObjectSerializer` — `org/h2/jdbc/JdbcConnection.java:1912`
- `JdbcConnection.getMetaData` — `org/h2/jdbc/JdbcConnection.java:329`
- `JdbcConnection.getMode` — `org/h2/jdbc/JdbcConnection.java:1880`
- `JdbcConnection.getNetworkTimeout` — `org/h2/jdbc/JdbcConnection.java:1851`
- `JdbcConnection.getSchema` — `org/h2/jdbc/JdbcConnection.java:1816`
- `JdbcConnection.getSession` — `org/h2/jdbc/JdbcConnection.java:344`
- `JdbcConnection.getStaticSettings` — `org/h2/jdbc/JdbcConnection.java:1888`

### `JdbcDatabaseMetaData` — `org/h2/jdbc/JdbcDatabaseMetaData.java:33`

- `JdbcDatabaseMetaData.allProceduresAreCallable` — `org/h2/jdbc/JdbcDatabaseMetaData.java:305`
- `JdbcDatabaseMetaData.allTablesAreSelectable` — `org/h2/jdbc/JdbcDatabaseMetaData.java:316`
- `JdbcDatabaseMetaData.autoCommitFailureClosesAllResultSets` — `org/h2/jdbc/JdbcDatabaseMetaData.java:2598`
- `JdbcDatabaseMetaData.dataDefinitionCausesTransactionCommit` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1814`
- `JdbcDatabaseMetaData.dataDefinitionIgnoredInTransactions` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1825`
- `JdbcDatabaseMetaData.deletesAreDetected` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1950`
- `JdbcDatabaseMetaData.doesMaxRowSizeIncludeBlobs` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1984`
- `JdbcDatabaseMetaData.generatedKeyAlwaysReturned` — `org/h2/jdbc/JdbcDatabaseMetaData.java:2694`
- `JdbcDatabaseMetaData.getAttributes` — `org/h2/jdbc/JdbcDatabaseMetaData.java:2414`
- `JdbcDatabaseMetaData.getBestRowIdentifier` — `org/h2/jdbc/JdbcDatabaseMetaData.java:711`
- `JdbcDatabaseMetaData.getCatalogSeparator` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1473`
- `JdbcDatabaseMetaData.getCatalogTerm` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1451`
- `JdbcDatabaseMetaData.getCatalogs` — `org/h2/jdbc/JdbcDatabaseMetaData.java:577`
- `JdbcDatabaseMetaData.getClientInfoProperties` — `org/h2/jdbc/JdbcDatabaseMetaData.java:2604`
- `JdbcDatabaseMetaData.getColumnPrivileges` — `org/h2/jdbc/JdbcDatabaseMetaData.java:633`
- `JdbcDatabaseMetaData.getColumns` — `org/h2/jdbc/JdbcDatabaseMetaData.java:204`
- `JdbcDatabaseMetaData.getConnection` — `org/h2/jdbc/JdbcDatabaseMetaData.java:437`
- `JdbcDatabaseMetaData.getCrossReference` — `org/h2/jdbc/JdbcDatabaseMetaData.java:882`
- `JdbcDatabaseMetaData.getDatabaseMajorVersion` — `org/h2/jdbc/JdbcDatabaseMetaData.java:2457`
- `JdbcDatabaseMetaData.getDatabaseMinorVersion` — `org/h2/jdbc/JdbcDatabaseMetaData.java:2472`
- `JdbcDatabaseMetaData.getDatabaseProductName` — `org/h2/jdbc/JdbcDatabaseMetaData.java:75`
- `JdbcDatabaseMetaData.getDatabaseProductVersion` — `org/h2/jdbc/JdbcDatabaseMetaData.java:88`
- `JdbcDatabaseMetaData.getDefaultTransactionIsolation` — `org/h2/jdbc/JdbcDatabaseMetaData.java:1995`
- `JdbcDatabaseMetaData.getDriverMajorVersion` — `org/h2/jdbc/JdbcDatabaseMetaData.java:53`

### `JdbcException` — `org/h2/jdbc/JdbcException.java:11`

- `JdbcException.getErrorCode` — `org/h2/jdbc/JdbcException.java:18`
- `JdbcException.getOriginalMessage` — `org/h2/jdbc/JdbcException.java:24`
- `JdbcException.getSQL` — `org/h2/jdbc/JdbcException.java:34`
- `JdbcException.setSQL` — `org/h2/jdbc/JdbcException.java:40`
- `JdbcException.toString` — `org/h2/jdbc/JdbcException.java:49`

### `JdbcLob` — `org/h2/jdbc/JdbcLob.java:27`

- `JdbcLob.call` — `org/h2/jdbc/JdbcLob.java:205`
- `JdbcLob.close` — `org/h2/jdbc/JdbcLob.java:38`
- `JdbcLob.free` — `org/h2/jdbc/JdbcLob.java:144`
- `JdbcLob.toString` — `org/h2/jdbc/JdbcLob.java:218`

### `JdbcParameterMetaData` — `org/h2/jdbc/JdbcParameterMetaData.java:25`

- `JdbcParameterMetaData.getParameterClassName` — `org/h2/jdbc/JdbcParameterMetaData.java:173`
- `JdbcParameterMetaData.getParameterCount` — `org/h2/jdbc/JdbcParameterMetaData.java:45`
- `JdbcParameterMetaData.getParameterMode` — `org/h2/jdbc/JdbcParameterMetaData.java:63`
- `JdbcParameterMetaData.getParameterType` — `org/h2/jdbc/JdbcParameterMetaData.java:81`
- `JdbcParameterMetaData.getParameterTypeName` — `org/h2/jdbc/JdbcParameterMetaData.java:194`
- `JdbcParameterMetaData.getPrecision` — `org/h2/jdbc/JdbcParameterMetaData.java:102`
- `JdbcParameterMetaData.getScale` — `org/h2/jdbc/JdbcParameterMetaData.java:120`
- `JdbcParameterMetaData.isNullable` — `org/h2/jdbc/JdbcParameterMetaData.java:138`
- `JdbcParameterMetaData.isSigned` — `org/h2/jdbc/JdbcParameterMetaData.java:155`
- `JdbcParameterMetaData.isWrapperFor` — `org/h2/jdbc/JdbcParameterMetaData.java:245`
- `JdbcParameterMetaData.toString` — `org/h2/jdbc/JdbcParameterMetaData.java:253`
- `JdbcParameterMetaData.unwrap` — `org/h2/jdbc/JdbcParameterMetaData.java:227`

### `JdbcPreparedStatement` — `org/h2/jdbc/JdbcPreparedStatement.java:81`

- `JdbcPreparedStatement.addBatch` — `org/h2/jdbc/JdbcPreparedStatement.java:326`
- `JdbcPreparedStatement.clearBatch` — `org/h2/jdbc/JdbcPreparedStatement.java:1222`
- `JdbcPreparedStatement.clearParameters` — `org/h2/jdbc/JdbcPreparedStatement.java:289`
- `JdbcPreparedStatement.close` — `org/h2/jdbc/JdbcPreparedStatement.java:1238`
- `JdbcPreparedStatement.execute` — `org/h2/jdbc/JdbcPreparedStatement.java:239`
- `JdbcPreparedStatement.executeBatch` — `org/h2/jdbc/JdbcPreparedStatement.java:1259`
- `JdbcPreparedStatement.executeLargeBatch` — `org/h2/jdbc/JdbcPreparedStatement.java:1292`
- `JdbcPreparedStatement.executeLargeUpdate` — `org/h2/jdbc/JdbcPreparedStatement.java:196`
- `JdbcPreparedStatement.executeQuery` — `org/h2/jdbc/JdbcPreparedStatement.java:115`
- `JdbcPreparedStatement.executeUpdate` — `org/h2/jdbc/JdbcPreparedStatement.java:168`
- `JdbcPreparedStatement.getMetaData` — `org/h2/jdbc/JdbcPreparedStatement.java:1201`
- `JdbcPreparedStatement.getParameterMetaData` — `org/h2/jdbc/JdbcPreparedStatement.java:1378`
- `JdbcPreparedStatement.setArray` — `org/h2/jdbc/JdbcPreparedStatement.java:980`
- `JdbcPreparedStatement.setAsciiStream` — `org/h2/jdbc/JdbcPreparedStatement.java:1084`
- `JdbcPreparedStatement.setBigDecimal` — `org/h2/jdbc/JdbcPreparedStatement.java:402`
- `JdbcPreparedStatement.setBinaryStream` — `org/h2/jdbc/JdbcPreparedStatement.java:1028`
- `JdbcPreparedStatement.setBlob` — `org/h2/jdbc/JdbcPreparedStatement.java:877`
- `JdbcPreparedStatement.setBoolean` — `org/h2/jdbc/JdbcPreparedStatement.java:626`
- `JdbcPreparedStatement.setByte` — `org/h2/jdbc/JdbcPreparedStatement.java:645`
- `JdbcPreparedStatement.setBytes` — `org/h2/jdbc/JdbcPreparedStatement.java:1006`
- `JdbcPreparedStatement.setCharacterStream` — `org/h2/jdbc/JdbcPreparedStatement.java:1140`
- `JdbcPreparedStatement.setClob` — `org/h2/jdbc/JdbcPreparedStatement.java:926`
- `JdbcPreparedStatement.setDate` — `org/h2/jdbc/JdbcPreparedStatement.java:427`
- `JdbcPreparedStatement.setDouble` — `org/h2/jdbc/JdbcPreparedStatement.java:721`

### `JdbcResultSet` — `org/h2/jdbc/JdbcResultSet.java:77`

- `JdbcResultSet.absolute` — `org/h2/jdbc/JdbcResultSet.java:3173`
- `JdbcResultSet.afterLast` — `org/h2/jdbc/JdbcResultSet.java:3105`
- `JdbcResultSet.beforeFirst` — `org/h2/jdbc/JdbcResultSet.java:3086`
- `JdbcResultSet.cancelRowUpdates` — `org/h2/jdbc/JdbcResultSet.java:3432`
- `JdbcResultSet.clearWarnings` — `org/h2/jdbc/JdbcResultSet.java:260`
- `JdbcResultSet.close` — `org/h2/jdbc/JdbcResultSet.java:188`
- `JdbcResultSet.deleteRow` — `org/h2/jdbc/JdbcResultSet.java:3387`
- `JdbcResultSet.findColumn` — `org/h2/jdbc/JdbcResultSet.java:175`
- `JdbcResultSet.first` — `org/h2/jdbc/JdbcResultSet.java:3125`
- `JdbcResultSet.getArray` — `org/h2/jdbc/JdbcResultSet.java:1320`
- `JdbcResultSet.getAsciiStream` — `org/h2/jdbc/JdbcResultSet.java:1375`
- `JdbcResultSet.getBigDecimal` — `org/h2/jdbc/JdbcResultSet.java:365`
- `JdbcResultSet.getBinaryStream` — `org/h2/jdbc/JdbcResultSet.java:1241`
- `JdbcResultSet.getBlob` — `org/h2/jdbc/JdbcResultSet.java:1150`
- `JdbcResultSet.getBoolean` — `org/h2/jdbc/JdbcResultSet.java:577`
- `JdbcResultSet.getByte` — `org/h2/jdbc/JdbcResultSet.java:626`
- `JdbcResultSet.getBytes` — `org/h2/jdbc/JdbcResultSet.java:1205`
- `JdbcResultSet.getCharacterStream` — `org/h2/jdbc/JdbcResultSet.java:1413`
- `JdbcResultSet.getClob` — `org/h2/jdbc/JdbcResultSet.java:1278`
- `JdbcResultSet.getConcurrency` — `org/h2/jdbc/JdbcResultSet.java:2887`
- `JdbcResultSet.getCursorName` — `org/h2/jdbc/JdbcResultSet.java:2853`
- `JdbcResultSet.getDate` — `org/h2/jdbc/JdbcResultSet.java:388`
- `JdbcResultSet.getDouble` — `org/h2/jdbc/JdbcResultSet.java:822`
- `JdbcResultSet.getFetchDirection` — `org/h2/jdbc/JdbcResultSet.java:2908`

### `JdbcResultSetMetaData` — `org/h2/jdbc/JdbcResultSetMetaData.java:21`

- `JdbcResultSetMetaData.getCatalogName` — `org/h2/jdbc/JdbcResultSetMetaData.java:163`
- `JdbcResultSetMetaData.getColumnClassName` — `org/h2/jdbc/JdbcResultSetMetaData.java:342`
- `JdbcResultSetMetaData.getColumnCount` — `org/h2/jdbc/JdbcResultSetMetaData.java:46`
- `JdbcResultSetMetaData.getColumnDisplaySize` — `org/h2/jdbc/JdbcResultSetMetaData.java:391`
- `JdbcResultSetMetaData.getColumnLabel` — `org/h2/jdbc/JdbcResultSetMetaData.java:64`
- `JdbcResultSetMetaData.getColumnName` — `org/h2/jdbc/JdbcResultSetMetaData.java:80`
- `JdbcResultSetMetaData.getColumnType` — `org/h2/jdbc/JdbcResultSetMetaData.java:97`
- `JdbcResultSetMetaData.getColumnTypeName` — `org/h2/jdbc/JdbcResultSetMetaData.java:113`
- `JdbcResultSetMetaData.getPrecision` — `org/h2/jdbc/JdbcResultSetMetaData.java:359`
- `JdbcResultSetMetaData.getScale` — `org/h2/jdbc/JdbcResultSetMetaData.java:375`
- `JdbcResultSetMetaData.getSchemaName` — `org/h2/jdbc/JdbcResultSetMetaData.java:129`
- `JdbcResultSetMetaData.getTableName` — `org/h2/jdbc/JdbcResultSetMetaData.java:146`
- `JdbcResultSetMetaData.isAutoIncrement` — `org/h2/jdbc/JdbcResultSetMetaData.java:180`
- `JdbcResultSetMetaData.isCaseSensitive` — `org/h2/jdbc/JdbcResultSetMetaData.java:197`
- `JdbcResultSetMetaData.isCurrency` — `org/h2/jdbc/JdbcResultSetMetaData.java:233`
- `JdbcResultSetMetaData.isDefinitelyWritable` — `org/h2/jdbc/JdbcResultSetMetaData.java:324`
- `JdbcResultSetMetaData.isNullable` — `org/h2/jdbc/JdbcResultSetMetaData.java:254`
- `JdbcResultSetMetaData.isReadOnly` — `org/h2/jdbc/JdbcResultSetMetaData.java:288`
- `JdbcResultSetMetaData.isSearchable` — `org/h2/jdbc/JdbcResultSetMetaData.java:215`
- `JdbcResultSetMetaData.isSigned` — `org/h2/jdbc/JdbcResultSetMetaData.java:271`
- `JdbcResultSetMetaData.isWrapperFor` — `org/h2/jdbc/JdbcResultSetMetaData.java:453`
- `JdbcResultSetMetaData.isWritable` — `org/h2/jdbc/JdbcResultSetMetaData.java:306`
- `JdbcResultSetMetaData.toString` — `org/h2/jdbc/JdbcResultSetMetaData.java:461`
- `JdbcResultSetMetaData.unwrap` — `org/h2/jdbc/JdbcResultSetMetaData.java:435`

### `JdbcSQLDataException` — `org/h2/jdbc/JdbcSQLDataException.java:17`

- `JdbcSQLDataException.getMessage` — `org/h2/jdbc/JdbcSQLDataException.java:47`
- `JdbcSQLDataException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLDataException.java:52`
- `JdbcSQLDataException.getSQL` — `org/h2/jdbc/JdbcSQLDataException.java:69`
- `JdbcSQLDataException.printStackTrace` — `org/h2/jdbc/JdbcSQLDataException.java:57`
- `JdbcSQLDataException.setSQL` — `org/h2/jdbc/JdbcSQLDataException.java:74`
- `JdbcSQLDataException.toString` — `org/h2/jdbc/JdbcSQLDataException.java:80`

### `JdbcSQLException` — `org/h2/jdbc/JdbcSQLException.java:17`

- `JdbcSQLException.getMessage` — `org/h2/jdbc/JdbcSQLException.java:47`
- `JdbcSQLException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLException.java:52`
- `JdbcSQLException.getSQL` — `org/h2/jdbc/JdbcSQLException.java:69`
- `JdbcSQLException.printStackTrace` — `org/h2/jdbc/JdbcSQLException.java:57`
- `JdbcSQLException.setSQL` — `org/h2/jdbc/JdbcSQLException.java:74`
- `JdbcSQLException.toString` — `org/h2/jdbc/JdbcSQLException.java:80`

### `JdbcSQLFeatureNotSupportedException` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:17`

- `JdbcSQLFeatureNotSupportedException.getMessage` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:48`
- `JdbcSQLFeatureNotSupportedException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:53`
- `JdbcSQLFeatureNotSupportedException.getSQL` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:70`
- `JdbcSQLFeatureNotSupportedException.printStackTrace` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:58`
- `JdbcSQLFeatureNotSupportedException.setSQL` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:75`
- `JdbcSQLFeatureNotSupportedException.toString` — `org/h2/jdbc/JdbcSQLFeatureNotSupportedException.java:81`

### `JdbcSQLIntegrityConstraintViolationException` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:17`

- `JdbcSQLIntegrityConstraintViolationException.getMessage` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:48`
- `JdbcSQLIntegrityConstraintViolationException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:53`
- `JdbcSQLIntegrityConstraintViolationException.getSQL` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:70`
- `JdbcSQLIntegrityConstraintViolationException.printStackTrace` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:58`
- `JdbcSQLIntegrityConstraintViolationException.setSQL` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:75`
- `JdbcSQLIntegrityConstraintViolationException.toString` — `org/h2/jdbc/JdbcSQLIntegrityConstraintViolationException.java:81`

### `JdbcSQLInvalidAuthorizationSpecException` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:17`

- `JdbcSQLInvalidAuthorizationSpecException.getMessage` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:48`
- `JdbcSQLInvalidAuthorizationSpecException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:53`
- `JdbcSQLInvalidAuthorizationSpecException.getSQL` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:70`
- `JdbcSQLInvalidAuthorizationSpecException.printStackTrace` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:58`
- `JdbcSQLInvalidAuthorizationSpecException.setSQL` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:75`
- `JdbcSQLInvalidAuthorizationSpecException.toString` — `org/h2/jdbc/JdbcSQLInvalidAuthorizationSpecException.java:81`

### `JdbcSQLNonTransientConnectionException` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:17`

- `JdbcSQLNonTransientConnectionException.getMessage` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:48`
- `JdbcSQLNonTransientConnectionException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:53`
- `JdbcSQLNonTransientConnectionException.getSQL` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:70`
- `JdbcSQLNonTransientConnectionException.printStackTrace` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:58`
- `JdbcSQLNonTransientConnectionException.setSQL` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:75`
- `JdbcSQLNonTransientConnectionException.toString` — `org/h2/jdbc/JdbcSQLNonTransientConnectionException.java:81`

### `JdbcSQLNonTransientException` — `org/h2/jdbc/JdbcSQLNonTransientException.java:17`

- `JdbcSQLNonTransientException.getMessage` — `org/h2/jdbc/JdbcSQLNonTransientException.java:47`
- `JdbcSQLNonTransientException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLNonTransientException.java:52`
- `JdbcSQLNonTransientException.getSQL` — `org/h2/jdbc/JdbcSQLNonTransientException.java:69`
- `JdbcSQLNonTransientException.printStackTrace` — `org/h2/jdbc/JdbcSQLNonTransientException.java:57`
- `JdbcSQLNonTransientException.setSQL` — `org/h2/jdbc/JdbcSQLNonTransientException.java:74`
- `JdbcSQLNonTransientException.toString` — `org/h2/jdbc/JdbcSQLNonTransientException.java:80`

### `JdbcSQLSyntaxErrorException` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:17`

- `JdbcSQLSyntaxErrorException.getMessage` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:47`
- `JdbcSQLSyntaxErrorException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:52`
- `JdbcSQLSyntaxErrorException.getSQL` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:69`
- `JdbcSQLSyntaxErrorException.printStackTrace` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:57`
- `JdbcSQLSyntaxErrorException.setSQL` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:74`
- `JdbcSQLSyntaxErrorException.toString` — `org/h2/jdbc/JdbcSQLSyntaxErrorException.java:80`

### `JdbcSQLTimeoutException` — `org/h2/jdbc/JdbcSQLTimeoutException.java:17`

- `JdbcSQLTimeoutException.getMessage` — `org/h2/jdbc/JdbcSQLTimeoutException.java:47`
- `JdbcSQLTimeoutException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLTimeoutException.java:52`
- `JdbcSQLTimeoutException.getSQL` — `org/h2/jdbc/JdbcSQLTimeoutException.java:69`
- `JdbcSQLTimeoutException.printStackTrace` — `org/h2/jdbc/JdbcSQLTimeoutException.java:57`
- `JdbcSQLTimeoutException.setSQL` — `org/h2/jdbc/JdbcSQLTimeoutException.java:74`
- `JdbcSQLTimeoutException.toString` — `org/h2/jdbc/JdbcSQLTimeoutException.java:80`

### `JdbcSQLTransactionRollbackException` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:17`

- `JdbcSQLTransactionRollbackException.getMessage` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:48`
- `JdbcSQLTransactionRollbackException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:53`
- `JdbcSQLTransactionRollbackException.getSQL` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:70`
- `JdbcSQLTransactionRollbackException.printStackTrace` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:58`
- `JdbcSQLTransactionRollbackException.setSQL` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:75`
- `JdbcSQLTransactionRollbackException.toString` — `org/h2/jdbc/JdbcSQLTransactionRollbackException.java:81`

### `JdbcSQLTransientException` — `org/h2/jdbc/JdbcSQLTransientException.java:17`

- `JdbcSQLTransientException.getMessage` — `org/h2/jdbc/JdbcSQLTransientException.java:47`
- `JdbcSQLTransientException.getOriginalMessage` — `org/h2/jdbc/JdbcSQLTransientException.java:52`
- `JdbcSQLTransientException.getSQL` — `org/h2/jdbc/JdbcSQLTransientException.java:69`
- `JdbcSQLTransientException.printStackTrace` — `org/h2/jdbc/JdbcSQLTransientException.java:57`
- `JdbcSQLTransientException.setSQL` — `org/h2/jdbc/JdbcSQLTransientException.java:74`
- `JdbcSQLTransientException.toString` — `org/h2/jdbc/JdbcSQLTransientException.java:80`

### `JdbcSQLXML` — `org/h2/jdbc/JdbcSQLXML.java:56`

- `JdbcSQLXML.getBinaryStream` — `org/h2/jdbc/JdbcSQLXML.java:117`
- `JdbcSQLXML.getCharacterStream` — `org/h2/jdbc/JdbcSQLXML.java:122`
- `JdbcSQLXML.getSource` — `org/h2/jdbc/JdbcSQLXML.java:128`
- `JdbcSQLXML.getString` — `org/h2/jdbc/JdbcSQLXML.java:181`
- `JdbcSQLXML.setBinaryStream` — `org/h2/jdbc/JdbcSQLXML.java:192`
- `JdbcSQLXML.setCharacterStream` — `org/h2/jdbc/JdbcSQLXML.java:204`
- `JdbcSQLXML.setResult` — `org/h2/jdbc/JdbcSQLXML.java:217`
- `JdbcSQLXML.setString` — `org/h2/jdbc/JdbcSQLXML.java:258`

### `JdbcSavepoint` — `org/h2/jdbc/JdbcSavepoint.java:22`

- `JdbcSavepoint.getSavepointId` — `org/h2/jdbc/JdbcSavepoint.java:81`
- `JdbcSavepoint.getSavepointName` — `org/h2/jdbc/JdbcSavepoint.java:99`
- `JdbcSavepoint.toString` — `org/h2/jdbc/JdbcSavepoint.java:116`

### `JdbcStatement` — `org/h2/jdbc/JdbcStatement.java:48`

- `JdbcStatement.addBatch` — `org/h2/jdbc/JdbcStatement.java:763`
- `JdbcStatement.cancel` — `org/h2/jdbc/JdbcStatement.java:682`
- `JdbcStatement.clearBatch` — `org/h2/jdbc/JdbcStatement.java:781`
- `JdbcStatement.clearWarnings` — `org/h2/jdbc/JdbcStatement.java:407`
- `JdbcStatement.close` — `org/h2/jdbc/JdbcStatement.java:352`
- `JdbcStatement.closeOnCompletion` — `org/h2/jdbc/JdbcStatement.java:1250`
- `JdbcStatement.enquoteIdentifier` — `org/h2/jdbc/JdbcStatement.java:1435`
- `JdbcStatement.execute` — `org/h2/jdbc/JdbcStatement.java:228`
- `JdbcStatement.executeBatch` — `org/h2/jdbc/JdbcStatement.java:799`
- `JdbcStatement.executeLargeBatch` — `org/h2/jdbc/JdbcStatement.java:843`
- `JdbcStatement.executeLargeUpdate` — `org/h2/jdbc/JdbcStatement.java:174`
- `JdbcStatement.executeQuery` — `org/h2/jdbc/JdbcStatement.java:82`
- `JdbcStatement.executeUpdate` — `org/h2/jdbc/JdbcStatement.java:144`
- `JdbcStatement.getConnection` — `org/h2/jdbc/JdbcStatement.java:380`
- `JdbcStatement.getFetchDirection` — `org/h2/jdbc/JdbcStatement.java:456`
- `JdbcStatement.getFetchSize` — `org/h2/jdbc/JdbcStatement.java:575`
- `JdbcStatement.getGeneratedKeys` — `org/h2/jdbc/JdbcStatement.java:914`
- `JdbcStatement.getLargeMaxRows` — `org/h2/jdbc/JdbcStatement.java:490`
- `JdbcStatement.getLargeUpdateCount` — `org/h2/jdbc/JdbcStatement.java:336`
- `JdbcStatement.getMaxFieldSize` — `org/h2/jdbc/JdbcStatement.java:625`
- `JdbcStatement.getMaxRows` — `org/h2/jdbc/JdbcStatement.java:473`
- `JdbcStatement.getMoreResults` — `org/h2/jdbc/JdbcStatement.java:940`
- `JdbcStatement.getQueryTimeout` — `org/h2/jdbc/JdbcStatement.java:723`
- `JdbcStatement.getResultSet` — `org/h2/jdbc/JdbcStatement.java:289`

## org.h2.jdbc.meta

### `DatabaseMeta` — `org/h2/jdbc/meta/DatabaseMeta.java:14`

- `DatabaseMeta.defaultNullOrdering` — `org/h2/jdbc/meta/DatabaseMeta.java:25`
- `DatabaseMeta.getAttributes` — `org/h2/jdbc/meta/DatabaseMeta.java:327`
- `DatabaseMeta.getBestRowIdentifier` — `org/h2/jdbc/meta/DatabaseMeta.java:196`
- `DatabaseMeta.getCatalogs` — `org/h2/jdbc/meta/DatabaseMeta.java:136`
- `DatabaseMeta.getColumnPrivileges` — `org/h2/jdbc/meta/DatabaseMeta.java:170`
- `DatabaseMeta.getColumns` — `org/h2/jdbc/meta/DatabaseMeta.java:156`
- `DatabaseMeta.getCrossReference` — `org/h2/jdbc/meta/DatabaseMeta.java:256`
- `DatabaseMeta.getDatabaseMajorVersion` — `org/h2/jdbc/meta/DatabaseMeta.java:336`
- `DatabaseMeta.getDatabaseMinorVersion` — `org/h2/jdbc/meta/DatabaseMeta.java:344`
- `DatabaseMeta.getDatabaseProductVersion` — `org/h2/jdbc/meta/DatabaseMeta.java:33`
- `DatabaseMeta.getExportedKeys` — `org/h2/jdbc/meta/DatabaseMeta.java:241`
- `DatabaseMeta.getFunctionColumns` — `org/h2/jdbc/meta/DatabaseMeta.java:378`
- `DatabaseMeta.getFunctions` — `org/h2/jdbc/meta/DatabaseMeta.java:365`
- `DatabaseMeta.getImportedKeys` — `org/h2/jdbc/meta/DatabaseMeta.java:230`
- `DatabaseMeta.getIndexInfo` — `org/h2/jdbc/meta/DatabaseMeta.java:279`
- `DatabaseMeta.getNumericFunctions` — `org/h2/jdbc/meta/DatabaseMeta.java:49`
- `DatabaseMeta.getPrimaryKeys` — `org/h2/jdbc/meta/DatabaseMeta.java:219`
- `DatabaseMeta.getProcedureColumns` — `org/h2/jdbc/meta/DatabaseMeta.java:105`
- `DatabaseMeta.getProcedures` — `org/h2/jdbc/meta/DatabaseMeta.java:92`
- `DatabaseMeta.getPseudoColumns` — `org/h2/jdbc/meta/DatabaseMeta.java:392`
- `DatabaseMeta.getSQLKeywords` — `org/h2/jdbc/meta/DatabaseMeta.java:41`
- `DatabaseMeta.getSchemas` — `org/h2/jdbc/meta/DatabaseMeta.java:128`
- `DatabaseMeta.getSearchStringEscape` — `org/h2/jdbc/meta/DatabaseMeta.java:81`
- `DatabaseMeta.getStringFunctions` — `org/h2/jdbc/meta/DatabaseMeta.java:57`

### `DatabaseMetaLegacy` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:29`

- `DatabaseMetaLegacy.defaultNullOrdering` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:48`
- `DatabaseMetaLegacy.getBestRowIdentifier` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:432`
- `DatabaseMetaLegacy.getCatalogs` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:268`
- `DatabaseMetaLegacy.getColumnPrivileges` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:387`
- `DatabaseMetaLegacy.getColumns` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:282`
- `DatabaseMetaLegacy.getCrossReference` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:540`
- `DatabaseMetaLegacy.getExportedKeys` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:512`
- `DatabaseMetaLegacy.getImportedKeys` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:484`
- `DatabaseMetaLegacy.getIndexInfo` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:600`
- `DatabaseMetaLegacy.getNumericFunctions` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:70`
- `DatabaseMetaLegacy.getPrimaryKeys` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:463`
- `DatabaseMetaLegacy.getProcedureColumns` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:143`
- `DatabaseMetaLegacy.getProcedures` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:120`
- `DatabaseMetaLegacy.getPseudoColumns` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:646`
- `DatabaseMetaLegacy.getSQLKeywords` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:53`
- `DatabaseMetaLegacy.getSchemas` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:259`
- `DatabaseMetaLegacy.getSearchStringEscape` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:115`
- `DatabaseMetaLegacy.getStringFunctions` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:75`
- `DatabaseMetaLegacy.getSystemFunctions` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:80`
- `DatabaseMetaLegacy.getTablePrivileges` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:411`
- `DatabaseMetaLegacy.getTableTypes` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:274`
- `DatabaseMetaLegacy.getTables` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:181`
- `DatabaseMetaLegacy.getTimeDateFunctions` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:85`
- `DatabaseMetaLegacy.getTypeInfo` — `org/h2/jdbc/meta/DatabaseMetaLegacy.java:575`

### `DatabaseMetaLocal` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:61`

- `DatabaseMetaLocal.defaultNullOrdering` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:133`
- `DatabaseMetaLocal.getBestRowIdentifier` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:801`
- `DatabaseMetaLocal.getCatalogs` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:500`
- `DatabaseMetaLocal.getColumnPrivileges` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:641`
- `DatabaseMetaLocal.getColumns` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:522`
- `DatabaseMetaLocal.getCrossReference` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:986`
- `DatabaseMetaLocal.getExportedKeys` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:951`
- `DatabaseMetaLocal.getImportedKeys` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:916`
- `DatabaseMetaLocal.getIndexInfo` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:1190`
- `DatabaseMetaLocal.getNumericFunctions` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:164`
- `DatabaseMetaLocal.getPrimaryKeys` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:863`
- `DatabaseMetaLocal.getProcedureColumns` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:292`
- `DatabaseMetaLocal.getProcedures` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:215`
- `DatabaseMetaLocal.getPseudoColumns` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:1310`
- `DatabaseMetaLocal.getSQLKeywords` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:138`
- `DatabaseMetaLocal.getSchemas` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:495`
- `DatabaseMetaLocal.getSearchStringEscape` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:210`
- `DatabaseMetaLocal.getStringFunctions` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:169`
- `DatabaseMetaLocal.getSystemFunctions` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:174`
- `DatabaseMetaLocal.getTablePrivileges` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:684`
- `DatabaseMetaLocal.getTableTypes` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:509`
- `DatabaseMetaLocal.getTables` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:414`
- `DatabaseMetaLocal.getTimeDateFunctions` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:179`
- `DatabaseMetaLocal.getTypeInfo` — `org/h2/jdbc/meta/DatabaseMetaLocal.java:1114`

### `DatabaseMetaRemote` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:29`

- `DatabaseMetaRemote.defaultNullOrdering` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:111`
- `DatabaseMetaRemote.getAttributes` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:284`
- `DatabaseMetaRemote.getBestRowIdentifier` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:220`
- `DatabaseMetaRemote.getCatalogs` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:191`
- `DatabaseMetaRemote.getColumnPrivileges` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:208`
- `DatabaseMetaRemote.getColumns` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:201`
- `DatabaseMetaRemote.getCrossReference` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:247`
- `DatabaseMetaRemote.getDatabaseMajorVersion` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:291`
- `DatabaseMetaRemote.getDatabaseMinorVersion` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:298`
- `DatabaseMetaRemote.getDatabaseProductVersion` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:118`
- `DatabaseMetaRemote.getExportedKeys` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:242`
- `DatabaseMetaRemote.getFunctionColumns` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:316`
- `DatabaseMetaRemote.getFunctions` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:310`
- `DatabaseMetaRemote.getImportedKeys` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:237`
- `DatabaseMetaRemote.getIndexInfo` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:259`
- `DatabaseMetaRemote.getNumericFunctions` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:132`
- `DatabaseMetaRemote.getPrimaryKeys` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:232`
- `DatabaseMetaRemote.getProcedureColumns` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:173`
- `DatabaseMetaRemote.getProcedures` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:167`
- `DatabaseMetaRemote.getPseudoColumns` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:323`
- `DatabaseMetaRemote.getSQLKeywords` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:125`
- `DatabaseMetaRemote.getSchemas` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:186`
- `DatabaseMetaRemote.getSearchStringEscape` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:160`
- `DatabaseMetaRemote.getStringFunctions` — `org/h2/jdbc/meta/DatabaseMetaRemote.java:139`

### `DatabaseMetaServer` — `org/h2/jdbc/meta/DatabaseMetaServer.java:57`

- `DatabaseMetaServer.process` — `org/h2/jdbc/meta/DatabaseMetaServer.java:67`

## org.h2.jdbcx

### `JdbcConnectionPool` — `org/h2/jdbcx/JdbcConnectionPool.java:66`

- `JdbcConnectionPool.connectionClosed` — `org/h2/jdbcx/JdbcConnectionPool.java:277`
- `JdbcConnectionPool.connectionErrorOccurred` — `org/h2/jdbcx/JdbcConnectionPool.java:287`
- `JdbcConnectionPool.create` — `org/h2/jdbcx/JdbcConnectionPool.java:97`
- `JdbcConnectionPool.dispose` — `org/h2/jdbcx/JdbcConnectionPool.java:169`
- `JdbcConnectionPool.getActiveConnections` — `org/h2/jdbcx/JdbcConnectionPool.java:299`
- `JdbcConnectionPool.getConnection` — `org/h2/jdbcx/JdbcConnectionPool.java:192`
- `JdbcConnectionPool.getLogWriter` — `org/h2/jdbcx/JdbcConnectionPool.java:307`
- `JdbcConnectionPool.getLoginTimeout` — `org/h2/jdbcx/JdbcConnectionPool.java:146`
- `JdbcConnectionPool.getMaxConnections` — `org/h2/jdbcx/JdbcConnectionPool.java:136`
- `JdbcConnectionPool.getParentLogger` — `org/h2/jdbcx/JdbcConnectionPool.java:353`
- `JdbcConnectionPool.isWrapperFor` — `org/h2/jdbcx/JdbcConnectionPool.java:345`
- `JdbcConnectionPool.setLogWriter` — `org/h2/jdbcx/JdbcConnectionPool.java:315`
- `JdbcConnectionPool.setLoginTimeout` — `org/h2/jdbcx/JdbcConnectionPool.java:158`
- `JdbcConnectionPool.setMaxConnections` — `org/h2/jdbcx/JdbcConnectionPool.java:124`
- `JdbcConnectionPool.unwrap` — `org/h2/jdbcx/JdbcConnectionPool.java:327`

### `JdbcConnectionPoolBackwardsCompat` — `org/h2/jdbcx/JdbcConnectionPoolBackwardsCompat.java:12`


### `JdbcDataSource` — `org/h2/jdbcx/JdbcDataSource.java:62`

- `JdbcDataSource.getConnection` — `org/h2/jdbcx/JdbcDataSource.java:154`
- `JdbcDataSource.getDescription` — `org/h2/jdbcx/JdbcDataSource.java:281`
- `JdbcDataSource.getLogWriter` — `org/h2/jdbcx/JdbcDataSource.java:131`
- `JdbcDataSource.getLoginTimeout` — `org/h2/jdbcx/JdbcDataSource.java:107`
- `JdbcDataSource.getParentLogger` — `org/h2/jdbcx/JdbcDataSource.java:407`
- `JdbcDataSource.getPassword` — `org/h2/jdbcx/JdbcDataSource.java:251`
- `JdbcDataSource.getPooledConnection` — `org/h2/jdbcx/JdbcDataSource.java:351`
- `JdbcDataSource.getReference` — `org/h2/jdbcx/JdbcDataSource.java:302`
- `JdbcDataSource.getURL` — `org/h2/jdbcx/JdbcDataSource.java:181`
- `JdbcDataSource.getUrl` — `org/h2/jdbcx/JdbcDataSource.java:203`
- `JdbcDataSource.getUser` — `org/h2/jdbcx/JdbcDataSource.java:261`
- `JdbcDataSource.getXAConnection` — `org/h2/jdbcx/JdbcDataSource.java:320`
- `JdbcDataSource.isWrapperFor` — `org/h2/jdbcx/JdbcDataSource.java:399`
- `JdbcDataSource.setDescription` — `org/h2/jdbcx/JdbcDataSource.java:291`
- `JdbcDataSource.setLogWriter` — `org/h2/jdbcx/JdbcDataSource.java:143`
- `JdbcDataSource.setLoginTimeout` — `org/h2/jdbcx/JdbcDataSource.java:120`
- `JdbcDataSource.setPassword` — `org/h2/jdbcx/JdbcDataSource.java:225`
- `JdbcDataSource.setPasswordChars` — `org/h2/jdbcx/JdbcDataSource.java:235`
- `JdbcDataSource.setURL` — `org/h2/jdbcx/JdbcDataSource.java:191`
- `JdbcDataSource.setUrl` — `org/h2/jdbcx/JdbcDataSource.java:215`
- `JdbcDataSource.setUser` — `org/h2/jdbcx/JdbcDataSource.java:271`
- `JdbcDataSource.toString` — `org/h2/jdbcx/JdbcDataSource.java:415`
- `JdbcDataSource.unwrap` — `org/h2/jdbcx/JdbcDataSource.java:381`

### `JdbcDataSourceBackwardsCompat` — `org/h2/jdbcx/JdbcDataSourceBackwardsCompat.java:12`


### `JdbcDataSourceFactory` — `org/h2/jdbcx/JdbcDataSourceFactory.java:24`

- `JdbcDataSourceFactory.getObjectInstance` — `org/h2/jdbcx/JdbcDataSourceFactory.java:56`
- `JdbcDataSourceFactory.getTraceSystem` — `org/h2/jdbcx/JdbcDataSourceFactory.java:82`

### `JdbcXAConnection` — `org/h2/jdbcx/JdbcXAConnection.java:34`

- `JdbcXAConnection.addConnectionEventListener` — `org/h2/jdbcx/JdbcXAConnection.java:113`
- `JdbcXAConnection.addStatementEventListener` — `org/h2/jdbcx/JdbcXAConnection.java:365`
- `JdbcXAConnection.close` — `org/h2/jdbcx/JdbcXAConnection.java:71`
- `JdbcXAConnection.commit` — `org/h2/jdbcx/JdbcXAConnection.java:337`
- `JdbcXAConnection.end` — `org/h2/jdbcx/JdbcXAConnection.java:286`
- `JdbcXAConnection.forget` — `org/h2/jdbcx/JdbcXAConnection.java:245`
- `JdbcXAConnection.getConnection` — `org/h2/jdbcx/JdbcXAConnection.java:95`
- `JdbcXAConnection.getTransactionTimeout` — `org/h2/jdbcx/JdbcXAConnection.java:150`
- `JdbcXAConnection.getXAResource` — `org/h2/jdbcx/JdbcXAConnection.java:61`
- `JdbcXAConnection.isClosed` — `org/h2/jdbcx/JdbcXAConnection.java:469`
- `JdbcXAConnection.isSameRM` — `org/h2/jdbcx/JdbcXAConnection.java:174`
- `JdbcXAConnection.prepare` — `org/h2/jdbcx/JdbcXAConnection.java:220`
- `JdbcXAConnection.recover` — `org/h2/jdbcx/JdbcXAConnection.java:188`
- `JdbcXAConnection.removeConnectionEventListener` — `org/h2/jdbcx/JdbcXAConnection.java:124`
- `JdbcXAConnection.removeStatementEventListener` — `org/h2/jdbcx/JdbcXAConnection.java:375`
- `JdbcXAConnection.rollback` — `org/h2/jdbcx/JdbcXAConnection.java:258`
- `JdbcXAConnection.setTransactionTimeout` — `org/h2/jdbcx/JdbcXAConnection.java:162`
- `JdbcXAConnection.start` — `org/h2/jdbcx/JdbcXAConnection.java:307`
- `JdbcXAConnection.toString` — `org/h2/jdbcx/JdbcXAConnection.java:383`

### `JdbcXid` — `org/h2/jdbcx/JdbcXid.java:18`

- `JdbcXid.getBranchQualifier` — `org/h2/jdbcx/JdbcXid.java:73`
- `JdbcXid.getFormatId` — `org/h2/jdbcx/JdbcXid.java:62`
- `JdbcXid.getGlobalTransactionId` — `org/h2/jdbcx/JdbcXid.java:84`

## org.h2.jmx

### `DatabaseInfo` — `org/h2/jmx/DatabaseInfo.java:30`

- `DatabaseInfo.getCacheSize` — `org/h2/jmx/DatabaseInfo.java:163`
- `DatabaseInfo.getCacheSizeMax` — `org/h2/jmx/DatabaseInfo.java:148`
- `DatabaseInfo.getFileReadCount` — `org/h2/jmx/DatabaseInfo.java:131`
- `DatabaseInfo.getFileSize` — `org/h2/jmx/DatabaseInfo.java:139`
- `DatabaseInfo.getFileWriteCount` — `org/h2/jmx/DatabaseInfo.java:123`
- `DatabaseInfo.getMode` — `org/h2/jmx/DatabaseInfo.java:108`
- `DatabaseInfo.getTraceLevel` — `org/h2/jmx/DatabaseInfo.java:113`
- `DatabaseInfo.getVersion` — `org/h2/jmx/DatabaseInfo.java:171`
- `DatabaseInfo.isExclusive` — `org/h2/jmx/DatabaseInfo.java:98`
- `DatabaseInfo.isReadOnly` — `org/h2/jmx/DatabaseInfo.java:103`
- `DatabaseInfo.listSessions` — `org/h2/jmx/DatabaseInfo.java:185`
- `DatabaseInfo.listSettings` — `org/h2/jmx/DatabaseInfo.java:176`
- `DatabaseInfo.registerMBean` — `org/h2/jmx/DatabaseInfo.java:69`
- `DatabaseInfo.setCacheSizeMax` — `org/h2/jmx/DatabaseInfo.java:156`
- `DatabaseInfo.setTraceLevel` — `org/h2/jmx/DatabaseInfo.java:118`
- `DatabaseInfo.unregisterMBean` — `org/h2/jmx/DatabaseInfo.java:89`

### `DatabaseInfoMBean` — `org/h2/jmx/DatabaseInfoMBean.java:14`

- `DatabaseInfoMBean.getCacheSize` — `org/h2/jmx/DatabaseInfoMBean.java:78`
- `DatabaseInfoMBean.getCacheSizeMax` — `org/h2/jmx/DatabaseInfoMBean.java:64`
- `DatabaseInfoMBean.getFileReadCount` — `org/h2/jmx/DatabaseInfoMBean.java:50`
- `DatabaseInfoMBean.getFileSize` — `org/h2/jmx/DatabaseInfoMBean.java:57`
- `DatabaseInfoMBean.getFileWriteCount` — `org/h2/jmx/DatabaseInfoMBean.java:43`
- `DatabaseInfoMBean.getMode` — `org/h2/jmx/DatabaseInfoMBean.java:36`
- `DatabaseInfoMBean.getTraceLevel` — `org/h2/jmx/DatabaseInfoMBean.java:92`
- `DatabaseInfoMBean.getVersion` — `org/h2/jmx/DatabaseInfoMBean.java:85`
- `DatabaseInfoMBean.isExclusive` — `org/h2/jmx/DatabaseInfoMBean.java:21`
- `DatabaseInfoMBean.isReadOnly` — `org/h2/jmx/DatabaseInfoMBean.java:28`
- `DatabaseInfoMBean.listSessions` — `org/h2/jmx/DatabaseInfoMBean.java:114`
- `DatabaseInfoMBean.listSettings` — `org/h2/jmx/DatabaseInfoMBean.java:106`
- `DatabaseInfoMBean.setCacheSizeMax` — `org/h2/jmx/DatabaseInfoMBean.java:71`
- `DatabaseInfoMBean.setTraceLevel` — `org/h2/jmx/DatabaseInfoMBean.java:99`

### `DocumentedMBean` — `org/h2/jmx/DocumentedMBean.java:21`

- `DocumentedMBean` — `org/h2/jmx/DocumentedMBean.java:34`

## org.h2.message

### `DbException` — `org/h2/message/DbException.java:45`

- `DbException.addSQL` — `org/h2/message/DbException.java:168`
- `DbException.buildMessageForException` — `org/h2/message/DbException.java:710`
- `DbException.convert` — `org/h2/message/DbException.java:390`
- `DbException.convertIOException` — `org/h2/message/DbException.java:446`
- `DbException.convertInvocation` — `org/h2/message/DbException.java:429`
- `DbException.fromUser` — `org/h2/message/DbException.java:233`
- `DbException.get` — `org/h2/message/DbException.java:187`
- `DbException.getErrorCode` — `org/h2/message/DbException.java:157`
- `DbException.getFileVersionError` — `org/h2/message/DbException.java:343`
- `DbException.getInternalError` — `org/h2/message/DbException.java:354`
- `DbException.getInvalidValueException` — `org/h2/message/DbException.java:297`
- `DbException.getJdbcSQLException` — `org/h2/message/DbException.java:463`
- `DbException.getSQLException` — `org/h2/message/DbException.java:148`
- `DbException.getSource` — `org/h2/message/DbException.java:759`
- `DbException.getSyntaxError` — `org/h2/message/DbException.java:245`
- `DbException.getUnsupportedException` — `org/h2/message/DbException.java:286`
- `DbException.getValueTooLongException` — `org/h2/message/DbException.java:325`
- `DbException.printNextExceptions` — `org/h2/message/DbException.java:727`
- `DbException.setSource` — `org/h2/message/DbException.java:763`
- `DbException.toSQLException` — `org/h2/message/DbException.java:375`
- `DbException.traceThrowable` — `org/h2/message/DbException.java:772`

### `Trace` — `org/h2/message/Trace.java:17`

- `Trace.debug` — `org/h2/message/Trace.java:302`
- `Trace.error` — `org/h2/message/Trace.java:171`
- `Trace.formatParams` — `org/h2/message/Trace.java:233`
- `Trace.info` — `org/h2/message/Trace.java:196`
- `Trace.infoCode` — `org/h2/message/Trace.java:337`
- `Trace.infoSQL` — `org/h2/message/Trace.java:260`
- `Trace.isDebugEnabled` — `org/h2/message/Trace.java:161`
- `Trace.isInfoEnabled` — `org/h2/message/Trace.java:152`
- `Trace.setLevel` — `org/h2/message/Trace.java:136`

### `TraceObject` — `org/h2/message/TraceObject.java:19`

- `TraceObject.getTraceId` — `org/h2/message/TraceObject.java:135`
- `TraceObject.getTraceObjectName` — `org/h2/message/TraceObject.java:143`

### `TraceSystem` — `org/h2/message/TraceSystem.java:36`

- `TraceSystem.close` — `org/h2/message/TraceSystem.java:376`
- `TraceSystem.getLevelFile` — `org/h2/message/TraceSystem.java:234`
- `TraceSystem.getTrace` — `org/h2/message/TraceSystem.java:140`
- `TraceSystem.isEnabled` — `org/h2/message/TraceSystem.java:163`
- `TraceSystem.setFileName` — `org/h2/message/TraceSystem.java:175`
- `TraceSystem.setLevelFile` — `org/h2/message/TraceSystem.java:206`
- `TraceSystem.setLevelSystemOut` — `org/h2/message/TraceSystem.java:193`
- `TraceSystem.setMaxFileSize` — `org/h2/message/TraceSystem.java:184`
- `TraceSystem.setName` — `org/h2/message/TraceSystem.java:382`
- `TraceSystem.setSysOut` — `org/h2/message/TraceSystem.java:129`
- `TraceSystem.write` — `org/h2/message/TraceSystem.java:261`

### `TraceWriterAdapter` — `org/h2/message/TraceWriterAdapter.java:24`

- `TraceWriterAdapter.isEnabled` — `org/h2/message/TraceWriterAdapter.java:35`
- `TraceWriterAdapter.setName` — `org/h2/message/TraceWriterAdapter.java:30`
- `TraceWriterAdapter.write` — `org/h2/message/TraceWriterAdapter.java:49`

## org.h2.mode

### `DefaultNullOrdering` — `org/h2/mode/DefaultNullOrdering.java:15`

- `DefaultNullOrdering.addExplicitNullOrdering` — `org/h2/mode/DefaultNullOrdering.java:73`
- `DefaultNullOrdering.compareNull` — `org/h2/mode/DefaultNullOrdering.java:90`
- `DefaultNullOrdering.valueOf` — `org/h2/mode/DefaultNullOrdering.java:49`

### `FormatTokenEnum` — `org/h2/mode/ToDateTokenizer.java:544`

- `FormatTokenEnum.parse` — `org/h2/mode/ToDateTokenizer.java:137`

### `FunctionInfo` — `org/h2/mode/FunctionInfo.java:11`


### `FunctionsDB2Derby` — `org/h2/mode/FunctionsDB2Derby.java:21`

- `FunctionsDB2Derby.getFunction` — `org/h2/mode/FunctionsDB2Derby.java:42`
- `FunctionsDB2Derby.getValue` — `org/h2/mode/FunctionsDB2Derby.java:52`
- `FunctionsDB2Derby.optimize` — `org/h2/mode/FunctionsDB2Derby.java:62`

### `FunctionsLegacy` — `org/h2/mode/FunctionsLegacy.java:19`

- `FunctionsLegacy.getFunction` — `org/h2/mode/FunctionsLegacy.java:40`
- `FunctionsLegacy.getValue` — `org/h2/mode/FunctionsLegacy.java:53`
- `FunctionsLegacy.optimize` — `org/h2/mode/FunctionsLegacy.java:64`

### `FunctionsMSSQLServer` — `org/h2/mode/FunctionsMSSQLServer.java:30`

- `FunctionsMSSQLServer.getFunction` — `org/h2/mode/FunctionsMSSQLServer.java:69`
- `FunctionsMSSQLServer.getValue` — `org/h2/mode/FunctionsMSSQLServer.java:98`
- `FunctionsMSSQLServer.optimize` — `org/h2/mode/FunctionsMSSQLServer.java:127`

### `FunctionsMySQL` — `org/h2/mode/FunctionsMySQL.java:35`

- `FunctionsMySQL.fromUnixTime` — `org/h2/mode/FunctionsMySQL.java:120`
- `FunctionsMySQL.getFunction` — `org/h2/mode/FunctionsMySQL.java:155`
- `FunctionsMySQL.getValue` — `org/h2/mode/FunctionsMySQL.java:203`
- `FunctionsMySQL.optimize` — `org/h2/mode/FunctionsMySQL.java:193`
- `FunctionsMySQL.unixTimestamp` — `org/h2/mode/FunctionsMySQL.java:98`

### `FunctionsOracle` — `org/h2/mode/FunctionsOracle.java:24`

- `FunctionsOracle.getFunction` — `org/h2/mode/FunctionsOracle.java:55`
- `FunctionsOracle.getValue` — `org/h2/mode/FunctionsOracle.java:102`
- `FunctionsOracle.optimize` — `org/h2/mode/FunctionsOracle.java:86`

### `FunctionsPostgreSQL` — `org/h2/mode/FunctionsPostgreSQL.java:41`

- `FunctionsPostgreSQL.getFunction` — `org/h2/mode/FunctionsPostgreSQL.java:142`
- `FunctionsPostgreSQL.getValue` — `org/h2/mode/FunctionsPostgreSQL.java:211`
- `FunctionsPostgreSQL.optimize` — `org/h2/mode/FunctionsPostgreSQL.java:189`

### `ModeFunction` — `org/h2/mode/ModeFunction.java:23`

- `ModeFunction.doneWithParameters` — `org/h2/mode/ModeFunction.java:182`
- `ModeFunction.getCompatibilityDateTimeValueFunction` — `org/h2/mode/ModeFunction.java:82`
- `ModeFunction.getFunction` — `org/h2/mode/ModeFunction.java:43`
- `ModeFunction.getName` — `org/h2/mode/ModeFunction.java:204`
- `ModeFunction.isEverything` — `org/h2/mode/ModeFunction.java:209`

### `OnDuplicateKeyValues` — `org/h2/mode/OnDuplicateKeyValues.java:20`

- `OnDuplicateKeyValues.getCost` — `org/h2/mode/OnDuplicateKeyValues.java:60`
- `OnDuplicateKeyValues.getType` — `org/h2/mode/OnDuplicateKeyValues.java:55`
- `OnDuplicateKeyValues.getUnenclosedSQL` — `org/h2/mode/OnDuplicateKeyValues.java:41`
- `OnDuplicateKeyValues.getValue` — `org/h2/mode/OnDuplicateKeyValues.java:32`
- `OnDuplicateKeyValues.isEverything` — `org/h2/mode/OnDuplicateKeyValues.java:46`

### `PgCatalogSchema` — `org/h2/mode/PgCatalogSchema.java:21`


### `PgCatalogTable` — `org/h2/mode/PgCatalogTable.java:40`

- `PgCatalogTable.generateRows` — `org/h2/mode/PgCatalogTable.java:336`
- `PgCatalogTable.getMaxDataModificationId` — `org/h2/mode/PgCatalogTable.java:680`

### `Regclass` — `org/h2/mode/Regclass.java:25`

- `Regclass.getCost` — `org/h2/mode/Regclass.java:78`
- `Regclass.getType` — `org/h2/mode/Regclass.java:59`
- `Regclass.getUnenclosedSQL` — `org/h2/mode/Regclass.java:73`
- `Regclass.getValue` — `org/h2/mode/Regclass.java:32`
- `Regclass.optimize` — `org/h2/mode/Regclass.java:64`

### `ToDateParser` — `org/h2/mode/ToDateParser.java:22`

- `ToDateParser.toDate` — `org/h2/mode/ToDateParser.java:353`
- `ToDateParser.toString` — `org/h2/mode/ToDateParser.java:303`
- `ToDateParser.toTimestamp` — `org/h2/mode/ToDateParser.java:327`
- `ToDateParser.toTimestampTz` — `org/h2/mode/ToDateParser.java:340`

## org.h2.mvstore

### `AppendOnlyMultiFileStore` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:28`

- `AppendOnlyMultiFileStore.backup` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:297`
- `AppendOnlyMultiFileStore.close` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:170`
- `AppendOnlyMultiFileStore.createChunk` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:87`
- `AppendOnlyMultiFileStore.getFillRate` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:278`
- `AppendOnlyMultiFileStore.markUsed` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:286`
- `AppendOnlyMultiFileStore.open` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:102`
- `AppendOnlyMultiFileStore.readFully` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:199`
- `AppendOnlyMultiFileStore.shouldSaveNow` — `org/h2/mvstore/AppendOnlyMultiFileStore.java:97`

### `Chunk` — `org/h2/mvstore/Chunk.java:26`

- `Chunk.asString` — `org/h2/mvstore/Chunk.java:321`
- `Chunk.compare` — `org/h2/mvstore/Chunk.java:610`
- `Chunk.equals` — `org/h2/mvstore/Chunk.java:312`
- `Chunk.getHeader` — `org/h2/mvstore/Chunk.java:364`
- `Chunk.hashCode` — `org/h2/mvstore/Chunk.java:306`
- `Chunk.instance` — `org/h2/mvstore/Chunk.java:603`
- `Chunk.toString` — `org/h2/mvstore/Chunk.java:593`

### `Cursor` — `org/h2/mvstore/Cursor.java:17`

- `Cursor.getKey` — `org/h2/mvstore/Cursor.java:107`
- `Cursor.getValue` — `org/h2/mvstore/Cursor.java:116`
- `Cursor.hasNext` — `org/h2/mvstore/Cursor.java:46`
- `Cursor.next` — `org/h2/mvstore/Cursor.java:94`
- `Cursor.skip` — `org/h2/mvstore/Cursor.java:136`

### `CursorPos` — `org/h2/mvstore/CursorPos.java:14`

- `CursorPos.toString` — `org/h2/mvstore/CursorPos.java:115`

### `DataUtils` — `org/h2/mvstore/DataUtils.java:26`

- `DataUtils.appendMap` — `org/h2/mvstore/DataUtils.java:690`
- `DataUtils.checkArgument` — `org/h2/mvstore/DataUtils.java:955`
- `DataUtils.composePagePos` — `org/h2/mvstore/DataUtils.java:627`
- `DataUtils.composeTocElement` — `org/h2/mvstore/DataUtils.java:660`
- `DataUtils.convertToIOException` — `org/h2/mvstore/DataUtils.java:1173`
- `DataUtils.copyExcept` — `org/h2/mvstore/DataUtils.java:420`
- `DataUtils.copyWithGap` — `org/h2/mvstore/DataUtils.java:400`
- `DataUtils.decodePageLength` — `org/h2/mvstore/DataUtils.java:559`
- `DataUtils.encodeLength` — `org/h2/mvstore/DataUtils.java:493`
- `DataUtils.formatMessage` — `org/h2/mvstore/DataUtils.java:1021`
- `DataUtils.getCheckValue` — `org/h2/mvstore/DataUtils.java:679`
- `DataUtils.getFletcher32` — `org/h2/mvstore/DataUtils.java:925`
- `DataUtils.getFromMap` — `org/h2/mvstore/DataUtils.java:882`
- `DataUtils.getMapName` — `org/h2/mvstore/DataUtils.java:870`
- `DataUtils.getPageChunkId` — `org/h2/mvstore/DataUtils.java:527`
- `DataUtils.getPageMapId` — `org/h2/mvstore/DataUtils.java:537`
- `DataUtils.getPageMaxLength` — `org/h2/mvstore/DataUtils.java:547`
- `DataUtils.getPageOffset` — `org/h2/mvstore/DataUtils.java:572`
- `DataUtils.getPageType` — `org/h2/mvstore/DataUtils.java:582`
- `DataUtils.getVarIntLen` — `org/h2/mvstore/DataUtils.java:188`
- `DataUtils.getVarLongLen` — `org/h2/mvstore/DataUtils.java:207`
- `DataUtils.isLeafPosition` — `org/h2/mvstore/DataUtils.java:591`
- `DataUtils.isPageSaved` — `org/h2/mvstore/DataUtils.java:601`
- `DataUtils.newIllegalArgumentException` — `org/h2/mvstore/DataUtils.java:969`

### `FileStore` — `org/h2/mvstore/FileStore.java:60`

- `FileStore.accountForRemovedPage` — `org/h2/mvstore/FileStore.java:2178`
- `FileStore.backup` — `org/h2/mvstore/FileStore.java:1432`
- `FileStore.bind` — `org/h2/mvstore/FileStore.java:281`
- `FileStore.clear` — `org/h2/mvstore/FileStore.java:1397`
- `FileStore.close` — `org/h2/mvstore/FileStore.java:314`
- `FileStore.compact` — `org/h2/mvstore/FileStore.java:937`
- `FileStore.compactStore` — `org/h2/mvstore/FileStore.java:955`
- `FileStore.compareTo` — `org/h2/mvstore/FileStore.java:2276`
- `FileStore.createChunk` — `org/h2/mvstore/FileStore.java:843`
- `FileStore.decide` — `org/h2/mvstore/FileStore.java:2375`
- `FileStore.deregisterMapRoot` — `org/h2/mvstore/FileStore.java:374`
- `FileStore.dropUnusedChunks` — `org/h2/mvstore/FileStore.java:695`
- `FileStore.executeFileStoreOperation` — `org/h2/mvstore/FileStore.java:1986`
- `FileStore.getAutoCommitDelay` — `org/h2/mvstore/FileStore.java:452`
- `FileStore.getBuffer` — `org/h2/mvstore/FileStore.java:2215`
- `FileStore.getCacheHitRatio` — `org/h2/mvstore/FileStore.java:1830`
- `FileStore.getCacheSize` — `org/h2/mvstore/FileStore.java:1768`
- `FileStore.getCacheSizeUsed` — `org/h2/mvstore/FileStore.java:1782`
- `FileStore.getChunksFillRate` — `org/h2/mvstore/FileStore.java:1692`
- `FileStore.getCreationTime` — `org/h2/mvstore/FileStore.java:1311`
- `FileStore.getDefaultRetentionTime` — `org/h2/mvstore/FileStore.java:1393`
- `FileStore.getFileName` — `org/h2/mvstore/FileStore.java:1416`
- `FileStore.getFillRate` — `org/h2/mvstore/FileStore.java:1322`
- `FileStore.getLayoutMap` — `org/h2/mvstore/FileStore.java:348`

### `FreeSpaceBitSet` — `org/h2/mvstore/FreeSpaceBitSet.java:15`

- `FreeSpaceBitSet.allocate` — `org/h2/mvstore/FreeSpaceBitSet.java:106`
- `FreeSpaceBitSet.clear` — `org/h2/mvstore/FreeSpaceBitSet.java:59`
- `FreeSpaceBitSet.free` — `org/h2/mvstore/FreeSpaceBitSet.java:196`
- `FreeSpaceBitSet.isFree` — `org/h2/mvstore/FreeSpaceBitSet.java:89`
- `FreeSpaceBitSet.isUsed` — `org/h2/mvstore/FreeSpaceBitSet.java:71`
- `FreeSpaceBitSet.markUsed` — `org/h2/mvstore/FreeSpaceBitSet.java:177`
- `FreeSpaceBitSet.toString` — `org/h2/mvstore/FreeSpaceBitSet.java:284`

### `MVMap` — `org/h2/mvstore/MVMap.java:35`

- `MVMap.append` — `org/h2/mvstore/MVMap.java:1364`
- `MVMap.ceilingKey` — `org/h2/mvstore/MVMap.java:325`
- `MVMap.clear` — `org/h2/mvstore/MVMap.java:441`
- `MVMap.contains` — `org/h2/mvstore/MVMap.java:763`
- `MVMap.containsKey` — `org/h2/mvstore/MVMap.java:433`
- `MVMap.create` — `org/h2/mvstore/MVMap.java:1518`
- `MVMap.cursor` — `org/h2/mvstore/MVMap.java:704`
- `MVMap.decide` — `org/h2/mvstore/MVMap.java:1607`
- `MVMap.defaultDecision` — `org/h2/mvstore/MVMap.java:1623`
- `MVMap.entrySet` — `org/h2/mvstore/MVMap.java:734`
- `MVMap.equals` — `org/h2/mvstore/MVMap.java:964`
- `MVMap.firstKey` — `org/h2/mvstore/MVMap.java:157`
- `MVMap.floorKey` — `org/h2/mvstore/MVMap.java:335`
- `MVMap.flushAndGetRoot` — `org/h2/mvstore/MVMap.java:839`
- `MVMap.get` — `org/h2/mvstore/MVMap.java:219`
- `MVMap.getId` — `org/h2/mvstore/MVMap.java:817`
- `MVMap.getKey` — `org/h2/mvstore/MVMap.java:178`
- `MVMap.getKeyIndex` — `org/h2/mvstore/MVMap.java:249`
- `MVMap.getKeyType` — `org/h2/mvstore/MVMap.java:608`
- `MVMap.getName` — `org/h2/mvstore/MVMap.java:799`
- `MVMap.getRoot` — `org/h2/mvstore/MVMap.java:830`
- `MVMap.getRootPage` — `org/h2/mvstore/MVMap.java:826`
- `MVMap.getStore` — `org/h2/mvstore/MVMap.java:803`
- `MVMap.getType` — `org/h2/mvstore/MVMap.java:1087`

### `MVStore` — `org/h2/mvstore/MVStore.java:132`

- `MVStore.adoptFileStore` — `org/h2/mvstore/MVStore.java:2193`
- `MVStore.autoCommitBufferSize` — `org/h2/mvstore/MVStore.java:2013`
- `MVStore.autoCommitDisabled` — `org/h2/mvstore/MVStore.java:1989`
- `MVStore.autoCompactFillRate` — `org/h2/mvstore/MVStore.java:2031`
- `MVStore.backgroundExceptionHandler` — `org/h2/mvstore/MVStore.java:2171`
- `MVStore.cacheConcurrency` — `org/h2/mvstore/MVStore.java:2115`
- `MVStore.cacheSize` — `org/h2/mvstore/MVStore.java:2104`
- `MVStore.close` — `org/h2/mvstore/MVStore.java:774`
- `MVStore.closeImmediately` — `org/h2/mvstore/MVStore.java:802`
- `MVStore.commit` — `org/h2/mvstore/MVStore.java:917`
- `MVStore.compact` — `org/h2/mvstore/MVStore.java:347`
- `MVStore.compactFile` — `org/h2/mvstore/MVStore.java:1114`
- `MVStore.compress` — `org/h2/mvstore/MVStore.java:2130`
- `MVStore.compressHigh` — `org/h2/mvstore/MVStore.java:2145`
- `MVStore.countNewPage` — `org/h2/mvstore/MVStore.java:1899`
- `MVStore.decrementVersionUsageCounter` — `org/h2/mvstore/MVStore.java:1870`
- `MVStore.deregisterVersionUsage` — `org/h2/mvstore/MVStore.java:1849`
- `MVStore.encryptionKey` — `org/h2/mvstore/MVStore.java:2057`
- `MVStore.executeFilestoreOperation` — `org/h2/mvstore/MVStore.java:1064`
- `MVStore.fileName` — `org/h2/mvstore/MVStore.java:2042`
- `MVStore.fileStore` — `org/h2/mvstore/MVStore.java:2189`
- `MVStore.fromString` — `org/h2/mvstore/MVStore.java:2219`
- `MVStore.getAutoCommitDelay` — `org/h2/mvstore/MVStore.java:1762`
- `MVStore.getAutoCommitMemory` — `org/h2/mvstore/MVStore.java:1772`

### `MVStoreException` — `org/h2/mvstore/MVStoreException.java:11`

- `MVStoreException.getErrorCode` — `org/h2/mvstore/MVStoreException.java:22`

### `MVStoreTool` — `org/h2/mvstore/MVStoreTool.java:33`

- `MVStoreTool.compact` — `org/h2/mvstore/MVStoreTool.java:444`
- `MVStoreTool.compactCleanUp` — `org/h2/mvstore/MVStoreTool.java:475`
- `MVStoreTool.createStorage` — `org/h2/mvstore/MVStoreTool.java:651`
- `MVStoreTool.dump` — `org/h2/mvstore/MVStoreTool.java:85`
- `MVStoreTool.getMemory` — `org/h2/mvstore/MVStoreTool.java:646`
- `MVStoreTool.info` — `org/h2/mvstore/MVStoreTool.java:94`
- `MVStoreTool.isMemoryEstimationAllowed` — `org/h2/mvstore/MVStoreTool.java:641`
- `MVStoreTool.main` — `org/h2/mvstore/MVStoreTool.java:54`
- `MVStoreTool.moveAtomicReplace` — `org/h2/mvstore/MVStoreTool.java:455`
- `MVStoreTool.read` — `org/h2/mvstore/MVStoreTool.java:663`
- `MVStoreTool.repair` — `org/h2/mvstore/MVStoreTool.java:495`
- `MVStoreTool.rollback` — `org/h2/mvstore/MVStoreTool.java:536`
- `MVStoreTool.write` — `org/h2/mvstore/MVStoreTool.java:500`

### `OffHeapStore` — `org/h2/mvstore/OffHeapStore.java:18`

- `OffHeapStore.backup` — `org/h2/mvstore/OffHeapStore.java:153`
- `OffHeapStore.free` — `org/h2/mvstore/OffHeapStore.java:66`
- `OffHeapStore.getDefaultRetentionTime` — `org/h2/mvstore/OffHeapStore.java:148`
- `OffHeapStore.open` — `org/h2/mvstore/OffHeapStore.java:27`
- `OffHeapStore.readFully` — `org/h2/mvstore/OffHeapStore.java:48`
- `OffHeapStore.toString` — `org/h2/mvstore/OffHeapStore.java:43`
- `OffHeapStore.truncate` — `org/h2/mvstore/OffHeapStore.java:124`
- `OffHeapStore.writeFully` — `org/h2/mvstore/OffHeapStore.java:79`

### `Page` — `org/h2/mvstore/Page.java:39`

- `Page.copy` — `org/h2/mvstore/Page.java:382`
- `Page.createEmptyLeaf` — `org/h2/mvstore/Page.java:156`
- `Page.createKeyStorage` — `org/h2/mvstore/Page.java:1001`
- `Page.createNode` — `org/h2/mvstore/Page.java:188`
- `Page.createRefStorage` — `org/h2/mvstore/Page.java:1033`
- `Page.dump` — `org/h2/mvstore/Page.java:1460`
- `Page.empty` — `org/h2/mvstore/Page.java:1090`
- `Page.expand` — `org/h2/mvstore/Page.java:1259`
- `Page.getAppendCursorPos` — `org/h2/mvstore/Page.java:986`
- `Page.getChildPage` — `org/h2/mvstore/Page.java:305`
- `Page.getChildPagePos` — `org/h2/mvstore/Page.java:313`
- `Page.getDiskSpaceUsed` — `org/h2/mvstore/Page.java:850`
- `Page.getKey` — `org/h2/mvstore/Page.java:295`
- `Page.getKeyCount` — `org/h2/mvstore/Page.java:328`
- `Page.getMapId` — `org/h2/mvstore/Page.java:272`
- `Page.getMemory` — `org/h2/mvstore/Page.java:833`
- `Page.getNodeType` — `org/h2/mvstore/Page.java:341`
- `Page.getPage` — `org/h2/mvstore/Page.java:1110`
- `Page.getPos` — `org/h2/mvstore/Page.java:348`
- `Page.getPrependCursorPos` — `org/h2/mvstore/Page.java:978`
- `Page.getRawChildPageCount` — `org/h2/mvstore/Page.java:827`
- `Page.getTotalCount` — `org/h2/mvstore/Page.java:484`
- `Page.getValue` — `org/h2/mvstore/Page.java:321`
- `Page.insertLeaf` — `org/h2/mvstore/Page.java:539`

### `RandomAccessStore` — `org/h2/mvstore/RandomAccessStore.java:28`

- `RandomAccessStore.clear` — `org/h2/mvstore/RandomAccessStore.java:821`
- `RandomAccessStore.compactMoveChunks` — `org/h2/mvstore/RandomAccessStore.java:504`
- `RandomAccessStore.createChunk` — `org/h2/mvstore/RandomAccessStore.java:65`
- `RandomAccessStore.getFillRate` — `org/h2/mvstore/RandomAccessStore.java:167`
- `RandomAccessStore.getMovePriority` — `org/h2/mvstore/RandomAccessStore.java:831`
- `RandomAccessStore.getRewriteCandidates` — `org/h2/mvstore/RandomAccessStore.java:847`
- `RandomAccessStore.isSpaceReused` — `org/h2/mvstore/RandomAccessStore.java:132`
- `RandomAccessStore.markUsed` — `org/h2/mvstore/RandomAccessStore.java:81`
- `RandomAccessStore.setReuseSpace` — `org/h2/mvstore/RandomAccessStore.java:137`
- `RandomAccessStore.shouldSaveNow` — `org/h2/mvstore/RandomAccessStore.java:123`

### `RootReference` — `org/h2/mvstore/RootReference.java:16`

- `RootReference.getTotalCount` — `org/h2/mvstore/RootReference.java:242`
- `RootReference.isLockedByCurrentThread` — `org/h2/mvstore/RootReference.java:201`
- `RootReference.needFlush` — `org/h2/mvstore/RootReference.java:238`
- `RootReference.toString` — `org/h2/mvstore/RootReference.java:247`

### `SFChunk` — `org/h2/mvstore/SFChunk.java:19`


### `SingleFileStore` — `org/h2/mvstore/SingleFileStore.java:28`

- `SingleFileStore.backup` — `org/h2/mvstore/SingleFileStore.java:217`
- `SingleFileStore.close` — `org/h2/mvstore/SingleFileStore.java:154`
- `SingleFileStore.correctFileName` — `org/h2/mvstore/SingleFileStore.java:241`
- `SingleFileStore.open` — `org/h2/mvstore/SingleFileStore.java:80`
- `SingleFileStore.readFully` — `org/h2/mvstore/SingleFileStore.java:59`
- `SingleFileStore.sync` — `org/h2/mvstore/SingleFileStore.java:176`
- `SingleFileStore.toString` — `org/h2/mvstore/SingleFileStore.java:54`
- `SingleFileStore.truncate` — `org/h2/mvstore/SingleFileStore.java:195`

### `StreamStore` — `org/h2/mvstore/StreamStore.java:38`

- `StreamStore.close` — `org/h2/mvstore/StreamStore.java:482`
- `StreamStore.get` — `org/h2/mvstore/StreamStore.java:411`
- `StreamStore.getMap` — `org/h2/mvstore/StreamStore.java:71`
- `StreamStore.getMaxBlockKey` — `org/h2/mvstore/StreamStore.java:235`
- `StreamStore.getMaxBlockSize` — `org/h2/mvstore/StreamStore.java:87`
- `StreamStore.getMinBlockSize` — `org/h2/mvstore/StreamStore.java:83`
- `StreamStore.getNextKey` — `org/h2/mvstore/StreamStore.java:79`
- `StreamStore.isInPlace` — `org/h2/mvstore/StreamStore.java:393`
- `StreamStore.length` — `org/h2/mvstore/StreamStore.java:357`
- `StreamStore.put` — `org/h2/mvstore/StreamStore.java:98`
- `StreamStore.read` — `org/h2/mvstore/StreamStore.java:451`
- `StreamStore.remove` — `org/h2/mvstore/StreamStore.java:276`
- `StreamStore.setNextKey` — `org/h2/mvstore/StreamStore.java:75`
- `StreamStore.skip` — `org/h2/mvstore/StreamStore.java:461`
- `StreamStore.toString` — `org/h2/mvstore/StreamStore.java:312`

### `WriteBuffer` — `org/h2/mvstore/WriteBuffer.java:13`

- `WriteBuffer.capacity` — `org/h2/mvstore/WriteBuffer.java:208`
- `WriteBuffer.clear` — `org/h2/mvstore/WriteBuffer.java:281`
- `WriteBuffer.get` — `org/h2/mvstore/WriteBuffer.java:247`
- `WriteBuffer.getBuffer` — `org/h2/mvstore/WriteBuffer.java:296`
- `WriteBuffer.limit` — `org/h2/mvstore/WriteBuffer.java:198`
- `WriteBuffer.position` — `org/h2/mvstore/WriteBuffer.java:218`
- `WriteBuffer.put` — `org/h2/mvstore/WriteBuffer.java:86`
- `WriteBuffer.putChar` — `org/h2/mvstore/WriteBuffer.java:97`
- `WriteBuffer.putDouble` — `org/h2/mvstore/WriteBuffer.java:152`
- `WriteBuffer.putFloat` — `org/h2/mvstore/WriteBuffer.java:141`
- `WriteBuffer.putInt` — `org/h2/mvstore/WriteBuffer.java:119`
- `WriteBuffer.putLong` — `org/h2/mvstore/WriteBuffer.java:130`
- `WriteBuffer.putShort` — `org/h2/mvstore/WriteBuffer.java:108`
- `WriteBuffer.putStringData` — `org/h2/mvstore/WriteBuffer.java:74`
- `WriteBuffer.putVarInt` — `org/h2/mvstore/WriteBuffer.java:51`
- `WriteBuffer.putVarLong` — `org/h2/mvstore/WriteBuffer.java:62`

## org.h2.mvstore.cache

### `CacheLongKeyLIRS` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:46`

- `CacheLongKeyLIRS.clear` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:87`
- `CacheLongKeyLIRS.containsKey` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:115`
- `CacheLongKeyLIRS.containsValue` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:466`
- `CacheLongKeyLIRS.entrySet` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:324`
- `CacheLongKeyLIRS.get` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:245`
- `CacheLongKeyLIRS.getHits` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:385`
- `CacheLongKeyLIRS.getMap` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:475`
- `CacheLongKeyLIRS.getMaxItemSize` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:99`
- `CacheLongKeyLIRS.getMaxMemory` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:315`
- `CacheLongKeyLIRS.getMemory` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:223`
- `CacheLongKeyLIRS.getMemoryOverhead` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:233`
- `CacheLongKeyLIRS.getMisses` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:398`
- `CacheLongKeyLIRS.getUsedMemory` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:282`
- `CacheLongKeyLIRS.isEmpty` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:456`
- `CacheLongKeyLIRS.keySet` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:333`
- `CacheLongKeyLIRS.keys` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:427`
- `CacheLongKeyLIRS.peek` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:127`
- `CacheLongKeyLIRS.put` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:139`
- `CacheLongKeyLIRS.putAll` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:491`
- `CacheLongKeyLIRS.remove` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:204`
- `CacheLongKeyLIRS.setMaxMemory` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:297`
- `CacheLongKeyLIRS.size` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:411`
- `CacheLongKeyLIRS.sizeHot` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:372`
- `CacheLongKeyLIRS.sizeMapArray` — `org/h2/mvstore/cache/CacheLongKeyLIRS.java:359`

### `FilePathCache` — `org/h2/mvstore/cache/FilePathCache.java:19`

- `FilePathCache.force` — `org/h2/mvstore/cache/FilePathCache.java:164`
- `FilePathCache.getScheme` — `org/h2/mvstore/cache/FilePathCache.java:43`
- `FilePathCache.open` — `org/h2/mvstore/cache/FilePathCache.java:38`
- `FilePathCache.position` — `org/h2/mvstore/cache/FilePathCache.java:74`
- `FilePathCache.read` — `org/h2/mvstore/cache/FilePathCache.java:85`
- `FilePathCache.size` — `org/h2/mvstore/cache/FilePathCache.java:128`
- `FilePathCache.toString` — `org/h2/mvstore/cache/FilePathCache.java:175`
- `FilePathCache.truncate` — `org/h2/mvstore/cache/FilePathCache.java:133`
- `FilePathCache.tryLock` — `org/h2/mvstore/cache/FilePathCache.java:169`
- `FilePathCache.wrap` — `org/h2/mvstore/cache/FilePathCache.java:33`
- `FilePathCache.write` — `org/h2/mvstore/cache/FilePathCache.java:140`

## org.h2.mvstore.db

### `LobStorageMap` — `org/h2/mvstore/db/LobStorageMap.java:56`

- `LobStorageMap.close` — `org/h2/mvstore/db/LobStorageMap.java:427`
- `LobStorageMap.compare` — `org/h2/mvstore/db/LobStorageMap.java:545`
- `LobStorageMap.compareTo` — `org/h2/mvstore/db/LobStorageMap.java:521`
- `LobStorageMap.copyLob` — `org/h2/mvstore/db/LobStorageMap.java:268`
- `LobStorageMap.createBlob` — `org/h2/mvstore/db/LobStorageMap.java:171`
- `LobStorageMap.createClob` — `org/h2/mvstore/db/LobStorageMap.java:201`
- `LobStorageMap.createStorage` — `org/h2/mvstore/db/LobStorageMap.java:566`
- `LobStorageMap.getInputStream` — `org/h2/mvstore/db/LobStorageMap.java:308`
- `LobStorageMap.getMemory` — `org/h2/mvstore/db/LobStorageMap.java:540`
- `LobStorageMap.isReadOnly` — `org/h2/mvstore/db/LobStorageMap.java:263`
- `LobStorageMap.openLobDataMap` — `org/h2/mvstore/db/LobStorageMap.java:105`
- `LobStorageMap.openLobMap` — `org/h2/mvstore/db/LobStorageMap.java:96`
- `LobStorageMap.read` — `org/h2/mvstore/db/LobStorageMap.java:356`
- `LobStorageMap.removeAllForTable` — `org/h2/mvstore/db/LobStorageMap.java:377`
- `LobStorageMap.removeLob` — `org/h2/mvstore/db/LobStorageMap.java:411`
- `LobStorageMap.write` — `org/h2/mvstore/db/LobStorageMap.java:550`

### `MVDelegateIndex` — `org/h2/mvstore/db/MVDelegateIndex.java:28`

- `MVDelegateIndex.add` — `org/h2/mvstore/db/MVDelegateIndex.java:62`
- `MVDelegateIndex.addBufferedRows` — `org/h2/mvstore/db/MVDelegateIndex.java:52`
- `MVDelegateIndex.addRowsToBuffer` — `org/h2/mvstore/db/MVDelegateIndex.java:47`
- `MVDelegateIndex.canGetFirstOrLast` — `org/h2/mvstore/db/MVDelegateIndex.java:77`
- `MVDelegateIndex.close` — `org/h2/mvstore/db/MVDelegateIndex.java:82`
- `MVDelegateIndex.find` — `org/h2/mvstore/db/MVDelegateIndex.java:87`
- `MVDelegateIndex.findFirstOrLast` — `org/h2/mvstore/db/MVDelegateIndex.java:92`
- `MVDelegateIndex.getColumnIndex` — `org/h2/mvstore/db/MVDelegateIndex.java:97`
- `MVDelegateIndex.getCost` — `org/h2/mvstore/db/MVDelegateIndex.java:107`
- `MVDelegateIndex.getMVMap` — `org/h2/mvstore/db/MVDelegateIndex.java:57`
- `MVDelegateIndex.getRow` — `org/h2/mvstore/db/MVDelegateIndex.java:67`
- `MVDelegateIndex.getRowCount` — `org/h2/mvstore/db/MVDelegateIndex.java:140`
- `MVDelegateIndex.getRowCountApproximation` — `org/h2/mvstore/db/MVDelegateIndex.java:145`
- `MVDelegateIndex.getRowFactory` — `org/h2/mvstore/db/MVDelegateIndex.java:42`
- `MVDelegateIndex.isFirstColumn` — `org/h2/mvstore/db/MVDelegateIndex.java:102`
- `MVDelegateIndex.isRowIdIndex` — `org/h2/mvstore/db/MVDelegateIndex.java:72`
- `MVDelegateIndex.needRebuild` — `org/h2/mvstore/db/MVDelegateIndex.java:115`
- `MVDelegateIndex.remove` — `org/h2/mvstore/db/MVDelegateIndex.java:120`
- `MVDelegateIndex.truncate` — `org/h2/mvstore/db/MVDelegateIndex.java:135`
- `MVDelegateIndex.update` — `org/h2/mvstore/db/MVDelegateIndex.java:125`

### `MVIndex` — `org/h2/mvstore/db/MVIndex.java:21`

- `MVIndex.addBufferedRows` — `org/h2/mvstore/db/MVIndex.java:43`
- `MVIndex.addRowsToBuffer` — `org/h2/mvstore/db/MVIndex.java:35`
- `MVIndex.getDiskSpaceUsed` — `org/h2/mvstore/db/MVIndex.java:48`
- `MVIndex.getMVMap` — `org/h2/mvstore/db/MVIndex.java:45`

### `MVPrimaryIndex` — `org/h2/mvstore/db/MVPrimaryIndex.java:40`

- `MVPrimaryIndex.add` — `org/h2/mvstore/db/MVPrimaryIndex.java:88`
- `MVPrimaryIndex.addBufferedRows` — `org/h2/mvstore/db/MVPrimaryIndex.java:429`
- `MVPrimaryIndex.addRowsToBuffer` — `org/h2/mvstore/db/MVPrimaryIndex.java:424`
- `MVPrimaryIndex.areRowsEquivalent` — `org/h2/mvstore/db/MVPrimaryIndex.java:439`
- `MVPrimaryIndex.canGetFirstOrLast` — `org/h2/mvstore/db/MVPrimaryIndex.java:383`
- `MVPrimaryIndex.close` — `org/h2/mvstore/db/MVPrimaryIndex.java:83`
- `MVPrimaryIndex.find` — `org/h2/mvstore/db/MVPrimaryIndex.java:231`
- `MVPrimaryIndex.findFirstOrLast` — `org/h2/mvstore/db/MVPrimaryIndex.java:388`
- `MVPrimaryIndex.get` — `org/h2/mvstore/db/MVPrimaryIndex.java:483`
- `MVPrimaryIndex.getColumnIndex` — `org/h2/mvstore/db/MVPrimaryIndex.java:355`
- `MVPrimaryIndex.getCost` — `org/h2/mvstore/db/MVPrimaryIndex.java:343`
- `MVPrimaryIndex.getCreateSQL` — `org/h2/mvstore/db/MVPrimaryIndex.java:65`
- `MVPrimaryIndex.getMVMap` — `org/h2/mvstore/db/MVPrimaryIndex.java:458`
- `MVPrimaryIndex.getMainIndexColumn` — `org/h2/mvstore/db/MVPrimaryIndex.java:78`
- `MVPrimaryIndex.getMapName` — `org/h2/mvstore/db/MVPrimaryIndex.java:419`
- `MVPrimaryIndex.getPlanSQL` — `org/h2/mvstore/db/MVPrimaryIndex.java:70`
- `MVPrimaryIndex.getRow` — `org/h2/mvstore/db/MVPrimaryIndex.java:333`
- `MVPrimaryIndex.getRowCount` — `org/h2/mvstore/db/MVPrimaryIndex.java:401`
- `MVPrimaryIndex.getRowCountApproximation` — `org/h2/mvstore/db/MVPrimaryIndex.java:415`
- `MVPrimaryIndex.getRowCountMax` — `org/h2/mvstore/db/MVPrimaryIndex.java:410`
- `MVPrimaryIndex.getSearchRow` — `org/h2/mvstore/db/MVPrimaryIndex.java:496`
- `MVPrimaryIndex.getTable` — `org/h2/mvstore/db/MVPrimaryIndex.java:328`
- `MVPrimaryIndex.isFirstColumn` — `org/h2/mvstore/db/MVPrimaryIndex.java:361`
- `MVPrimaryIndex.isRowIdIndex` — `org/h2/mvstore/db/MVPrimaryIndex.java:434`

### `MVSecondaryIndex` — `org/h2/mvstore/db/MVSecondaryIndex.java:42`

- `MVSecondaryIndex.add` — `org/h2/mvstore/db/MVSecondaryIndex.java:196`
- `MVSecondaryIndex.addBufferedRows` — `org/h2/mvstore/db/MVSecondaryIndex.java:140`
- `MVSecondaryIndex.addRowsToBuffer` — `org/h2/mvstore/db/MVSecondaryIndex.java:91`
- `MVSecondaryIndex.canFindNext` — `org/h2/mvstore/db/MVSecondaryIndex.java:374`
- `MVSecondaryIndex.canGetColumnValue` — `org/h2/mvstore/db/MVSecondaryIndex.java:300`
- `MVSecondaryIndex.canGetFirstOrLast` — `org/h2/mvstore/db/MVSecondaryIndex.java:334`
- `MVSecondaryIndex.close` — `org/h2/mvstore/db/MVSecondaryIndex.java:191`
- `MVSecondaryIndex.compare` — `org/h2/mvstore/db/MVSecondaryIndex.java:133`
- `MVSecondaryIndex.find` — `org/h2/mvstore/db/MVSecondaryIndex.java:271`
- `MVSecondaryIndex.findFirstOrLast` — `org/h2/mvstore/db/MVSecondaryIndex.java:339`
- `MVSecondaryIndex.findNext` — `org/h2/mvstore/db/MVSecondaryIndex.java:379`
- `MVSecondaryIndex.get` — `org/h2/mvstore/db/MVSecondaryIndex.java:422`
- `MVSecondaryIndex.getCost` — `org/h2/mvstore/db/MVSecondaryIndex.java:307`
- `MVSecondaryIndex.getMVMap` — `org/h2/mvstore/db/MVSecondaryIndex.java:398`
- `MVSecondaryIndex.getRowCount` — `org/h2/mvstore/db/MVSecondaryIndex.java:359`
- `MVSecondaryIndex.getRowCountApproximation` — `org/h2/mvstore/db/MVSecondaryIndex.java:365`
- `MVSecondaryIndex.getSearchRow` — `org/h2/mvstore/db/MVSecondaryIndex.java:433`
- `MVSecondaryIndex.getTable` — `org/h2/mvstore/db/MVSecondaryIndex.java:295`
- `MVSecondaryIndex.hasNext` — `org/h2/mvstore/db/MVSecondaryIndex.java:112`
- `MVSecondaryIndex.needRebuild` — `org/h2/mvstore/db/MVSecondaryIndex.java:350`
- `MVSecondaryIndex.next` — `org/h2/mvstore/db/MVSecondaryIndex.java:120`
- `MVSecondaryIndex.previous` — `org/h2/mvstore/db/MVSecondaryIndex.java:445`
- `MVSecondaryIndex.remove` — `org/h2/mvstore/db/MVSecondaryIndex.java:249`
- `MVSecondaryIndex.truncate` — `org/h2/mvstore/db/MVSecondaryIndex.java:328`

### `MVSpatialIndex` — `org/h2/mvstore/db/MVSpatialIndex.java:51`

- `MVSpatialIndex.add` — `org/h2/mvstore/db/MVSpatialIndex.java:129`
- `MVSpatialIndex.addBufferedRows` — `org/h2/mvstore/db/MVSpatialIndex.java:119`
- `MVSpatialIndex.addRowsToBuffer` — `org/h2/mvstore/db/MVSpatialIndex.java:114`
- `MVSpatialIndex.close` — `org/h2/mvstore/db/MVSpatialIndex.java:124`
- `MVSpatialIndex.find` — `org/h2/mvstore/db/MVSpatialIndex.java:196`
- `MVSpatialIndex.findByGeometry` — `org/h2/mvstore/db/MVSpatialIndex.java:204`
- `MVSpatialIndex.get` — `org/h2/mvstore/db/MVSpatialIndex.java:377`
- `MVSpatialIndex.getBounds` — `org/h2/mvstore/db/MVSpatialIndex.java:222`
- `MVSpatialIndex.getCost` — `org/h2/mvstore/db/MVSpatialIndex.java:282`
- `MVSpatialIndex.getEstimatedBounds` — `org/h2/mvstore/db/MVSpatialIndex.java:238`
- `MVSpatialIndex.getMVMap` — `org/h2/mvstore/db/MVSpatialIndex.java:354`
- `MVSpatialIndex.getRowCount` — `org/h2/mvstore/db/MVSpatialIndex.java:325`
- `MVSpatialIndex.getRowCountApproximation` — `org/h2/mvstore/db/MVSpatialIndex.java:331`
- `MVSpatialIndex.getSearchRow` — `org/h2/mvstore/db/MVSpatialIndex.java:388`
- `MVSpatialIndex.getTable` — `org/h2/mvstore/db/MVSpatialIndex.java:277`
- `MVSpatialIndex.hasNext` — `org/h2/mvstore/db/MVSpatialIndex.java:439`
- `MVSpatialIndex.needRebuild` — `org/h2/mvstore/db/MVSpatialIndex.java:316`
- `MVSpatialIndex.next` — `org/h2/mvstore/db/MVSpatialIndex.java:399`
- `MVSpatialIndex.previous` — `org/h2/mvstore/db/MVSpatialIndex.java:407`
- `MVSpatialIndex.remove` — `org/h2/mvstore/db/MVSpatialIndex.java:175`
- `MVSpatialIndex.truncate` — `org/h2/mvstore/db/MVSpatialIndex.java:310`

### `MVTable` — `org/h2/mvstore/db/MVTable.java:53`

- `MVTable.addIndex` — `org/h2/mvstore/db/MVTable.java:337`
- `MVTable.addRow` — `org/h2/mvstore/db/MVTable.java:516`
- `MVTable.canDrop` — `org/h2/mvstore/db/MVTable.java:842`
- `MVTable.canGetRowCount` — `org/h2/mvstore/db/MVTable.java:847`
- `MVTable.canTruncate` — `org/h2/mvstore/db/MVTable.java:852`
- `MVTable.checkDeadlock` — `org/h2/mvstore/db/MVTable.java:867`
- `MVTable.checkSupportAlter` — `org/h2/mvstore/db/MVTable.java:916`
- `MVTable.close` — `org/h2/mvstore/db/MVTable.java:327`
- `MVTable.getContainsLargeObject` — `org/h2/mvstore/db/MVTable.java:920`
- `MVTable.getDiskSpaceUsed` — `org/h2/mvstore/db/MVTable.java:629`
- `MVTable.getEventText` — `org/h2/mvstore/db/MVTable.java:88`
- `MVTable.getIndexes` — `org/h2/mvstore/db/MVTable.java:583`
- `MVTable.getMainIndexColumn` — `org/h2/mvstore/db/MVTable.java:712`
- `MVTable.getMapName` — `org/h2/mvstore/db/MVTable.java:162`
- `MVTable.getMaxDataModificationId` — `org/h2/mvstore/db/MVTable.java:588`
- `MVTable.getRow` — `org/h2/mvstore/db/MVTable.java:332`
- `MVTable.getRowCount` — `org/h2/mvstore/db/MVTable.java:619`
- `MVTable.getRowCountApproximation` — `org/h2/mvstore/db/MVTable.java:624`
- `MVTable.getRowIdColumn` — `org/h2/mvstore/db/MVTable.java:925`
- `MVTable.getScanIndex` — `org/h2/mvstore/db/MVTable.java:578`
- `MVTable.getTableType` — `org/h2/mvstore/db/MVTable.java:935`
- `MVTable.isDeterministic` — `org/h2/mvstore/db/MVTable.java:940`
- `MVTable.isLockedExclusively` — `org/h2/mvstore/db/MVTable.java:945`
- `MVTable.isLockedExclusivelyBy` — `org/h2/mvstore/db/MVTable.java:950`

### `MVTempResult` — `org/h2/mvstore/db/MVTempResult.java:34`

- `MVTempResult.addRows` — `org/h2/mvstore/db/MVTempResult.java:197`
- `MVTempResult.close` — `org/h2/mvstore/db/MVTempResult.java:53`
- `MVTempResult.of` — `org/h2/mvstore/db/MVTempResult.java:80`

### `NullValueDataType` — `org/h2/mvstore/db/NullValueDataType.java:20`

- `NullValueDataType.binarySearch` — `org/h2/mvstore/db/NullValueDataType.java:36`
- `NullValueDataType.compare` — `org/h2/mvstore/db/NullValueDataType.java:31`
- `NullValueDataType.createStorage` — `org/h2/mvstore/db/NullValueDataType.java:69`
- `NullValueDataType.getMemory` — `org/h2/mvstore/db/NullValueDataType.java:41`
- `NullValueDataType.isMemoryEstimationAllowed` — `org/h2/mvstore/db/NullValueDataType.java:46`
- `NullValueDataType.read` — `org/h2/mvstore/db/NullValueDataType.java:59`
- `NullValueDataType.write` — `org/h2/mvstore/db/NullValueDataType.java:51`

### `RowDataType` — `org/h2/mvstore/db/RowDataType.java:29`

- `RowDataType.binarySearch` — `org/h2/mvstore/db/RowDataType.java:113`
- `RowDataType.compare` — `org/h2/mvstore/db/RowDataType.java:73`
- `RowDataType.create` — `org/h2/mvstore/db/RowDataType.java:239`
- `RowDataType.createStorage` — `org/h2/mvstore/db/RowDataType.java:68`
- `RowDataType.equals` — `org/h2/mvstore/db/RowDataType.java:185`
- `RowDataType.getColumnCount` — `org/h2/mvstore/db/RowDataType.java:59`
- `RowDataType.getFactory` — `org/h2/mvstore/db/RowDataType.java:228`
- `RowDataType.getIndexes` — `org/h2/mvstore/db/RowDataType.java:47`
- `RowDataType.getMemory` — `org/h2/mvstore/db/RowDataType.java:142`
- `RowDataType.getRowFactory` — `org/h2/mvstore/db/RowDataType.java:51`
- `RowDataType.hashCode` — `org/h2/mvstore/db/RowDataType.java:199`
- `RowDataType.isStoreKeys` — `org/h2/mvstore/db/RowDataType.java:63`
- `RowDataType.read` — `org/h2/mvstore/db/RowDataType.java:147`
- `RowDataType.save` — `org/h2/mvstore/db/RowDataType.java:209`
- `RowDataType.setRowFactory` — `org/h2/mvstore/db/RowDataType.java:55`
- `RowDataType.write` — `org/h2/mvstore/db/RowDataType.java:168`

### `SpatialKey` — `org/h2/mvstore/db/SpatialKey.java:18`

- `SpatialKey.clone` — `org/h2/mvstore/db/SpatialKey.java:60`
- `SpatialKey.compareTypeSafe` — `org/h2/mvstore/db/SpatialKey.java:99`
- `SpatialKey.equals` — `org/h2/mvstore/db/SpatialKey.java:85`
- `SpatialKey.equalsIgnoringId` — `org/h2/mvstore/db/SpatialKey.java:110`
- `SpatialKey.getId` — `org/h2/mvstore/db/SpatialKey.java:65`
- `SpatialKey.getSQL` — `org/h2/mvstore/db/SpatialKey.java:115`
- `SpatialKey.getString` — `org/h2/mvstore/db/SpatialKey.java:138`
- `SpatialKey.getType` — `org/h2/mvstore/db/SpatialKey.java:128`
- `SpatialKey.getValueType` — `org/h2/mvstore/db/SpatialKey.java:133`
- `SpatialKey.hashCode` — `org/h2/mvstore/db/SpatialKey.java:80`
- `SpatialKey.isNull` — `org/h2/mvstore/db/SpatialKey.java:70`
- `SpatialKey.max` — `org/h2/mvstore/db/SpatialKey.java:50`
- `SpatialKey.min` — `org/h2/mvstore/db/SpatialKey.java:40`
- `SpatialKey.setMax` — `org/h2/mvstore/db/SpatialKey.java:55`
- `SpatialKey.setMin` — `org/h2/mvstore/db/SpatialKey.java:45`
- `SpatialKey.toString` — `org/h2/mvstore/db/SpatialKey.java:75`

### `Store` — `org/h2/mvstore/db/Store.java:41`

- `Store.close` — `org/h2/mvstore/db/Store.java:352`
- `Store.closeImmediately` — `org/h2/mvstore/db/Store.java:256`
- `Store.compactFile` — `org/h2/mvstore/db/Store.java:341`
- `Store.createTable` — `org/h2/mvstore/db/Store.java:221`
- `Store.flush` — `org/h2/mvstore/db/Store.java:247`
- `Store.getInDoubtTransactions` — `org/h2/mvstore/db/Store.java:304`
- `Store.getInvalidExpressionTypeException` — `org/h2/mvstore/db/Store.java:188`
- `Store.getMvStore` — `org/h2/mvstore/db/Store.java:197`
- `Store.getTable` — `org/h2/mvstore/db/Store.java:211`
- `Store.getTransactionStore` — `org/h2/mvstore/db/Store.java:201`
- `Store.nextTemporaryMapName` — `org/h2/mvstore/db/Store.java:287`
- `Store.prepareCommit` — `org/h2/mvstore/db/Store.java:297`
- `Store.removeTable` — `org/h2/mvstore/db/Store.java:236`
- `Store.removeTemporaryMaps` — `org/h2/mvstore/db/Store.java:269`
- `Store.setCacheSize` — `org/h2/mvstore/db/Store.java:320`
- `Store.statisticsEnd` — `org/h2/mvstore/db/Store.java:376`
- `Store.statisticsStart` — `org/h2/mvstore/db/Store.java:366`
- `Store.sync` — `org/h2/mvstore/db/Store.java:327`

### `ValueDataType` — `org/h2/mvstore/db/ValueDataType.java:78`

- `ValueDataType.compare` — `org/h2/mvstore/db/ValueDataType.java:161`
- `ValueDataType.compareValues` — `org/h2/mvstore/db/ValueDataType.java:242`
- `ValueDataType.create` — `org/h2/mvstore/db/ValueDataType.java:869`
- `ValueDataType.createStorage` — `org/h2/mvstore/db/ValueDataType.java:156`
- `ValueDataType.equals` — `org/h2/mvstore/db/ValueDataType.java:815`
- `ValueDataType.getFactory` — `org/h2/mvstore/db/ValueDataType.java:860`
- `ValueDataType.getMemory` — `org/h2/mvstore/db/ValueDataType.java:264`
- `ValueDataType.getRowFactory` — `org/h2/mvstore/db/ValueDataType.java:147`
- `ValueDataType.hashCode` — `org/h2/mvstore/db/ValueDataType.java:832`
- `ValueDataType.read` — `org/h2/mvstore/db/ValueDataType.java:269`
- `ValueDataType.save` — `org/h2/mvstore/db/ValueDataType.java:839`
- `ValueDataType.setRowFactory` — `org/h2/mvstore/db/ValueDataType.java:151`
- `ValueDataType.write` — `org/h2/mvstore/db/ValueDataType.java:274`
- `ValueDataType.writeLong` — `org/h2/mvstore/db/ValueDataType.java:555`

## org.h2.mvstore.rtree

### `MVRTreeMap` — `org/h2/mvstore/rtree/MVRTreeMap.java:25`

- `MVRTreeMap.add` — `org/h2/mvstore/rtree/MVRTreeMap.java:295`
- `MVRTreeMap.addNodeKeys` — `org/h2/mvstore/rtree/MVRTreeMap.java:425`
- `MVRTreeMap.cloneIt` — `org/h2/mvstore/rtree/MVRTreeMap.java:47`
- `MVRTreeMap.create` — `org/h2/mvstore/rtree/MVRTreeMap.java:622`
- `MVRTreeMap.dimensions` — `org/h2/mvstore/rtree/MVRTreeMap.java:603`
- `MVRTreeMap.findContainedKeys` — `org/h2/mvstore/rtree/MVRTreeMap.java:68`
- `MVRTreeMap.findIntersectingKeys` — `org/h2/mvstore/rtree/MVRTreeMap.java:57`
- `MVRTreeMap.get` — `org/h2/mvstore/rtree/MVRTreeMap.java:84`
- `MVRTreeMap.getType` — `org/h2/mvstore/rtree/MVRTreeMap.java:577`
- `MVRTreeMap.hasNext` — `org/h2/mvstore/rtree/MVRTreeMap.java:466`
- `MVRTreeMap.isQuadraticSplit` — `org/h2/mvstore/rtree/MVRTreeMap.java:436`
- `MVRTreeMap.next` — `org/h2/mvstore/rtree/MVRTreeMap.java:489`
- `MVRTreeMap.operate` — `org/h2/mvstore/rtree/MVRTreeMap.java:117`
- `MVRTreeMap.put` — `org/h2/mvstore/rtree/MVRTreeMap.java:284`
- `MVRTreeMap.remove` — `org/h2/mvstore/rtree/MVRTreeMap.java:112`
- `MVRTreeMap.setQuadraticSplit` — `org/h2/mvstore/rtree/MVRTreeMap.java:440`
- `MVRTreeMap.skip` — `org/h2/mvstore/rtree/MVRTreeMap.java:482`
- `MVRTreeMap.valueType` — `org/h2/mvstore/rtree/MVRTreeMap.java:616`

### `Spatial` — `org/h2/mvstore/rtree/Spatial.java:15`

- `Spatial.clone` — `org/h2/mvstore/rtree/Spatial.java:55`
- `Spatial.equalsIgnoringId` — `org/h2/mvstore/rtree/Spatial.java:75`
- `Spatial.getId` — `org/h2/mvstore/rtree/Spatial.java:61`
- `Spatial.isNull` — `org/h2/mvstore/rtree/Spatial.java:67`
- `Spatial.max` — `org/h2/mvstore/rtree/Spatial.java:39`
- `Spatial.min` — `org/h2/mvstore/rtree/Spatial.java:23`
- `Spatial.setMax` — `org/h2/mvstore/rtree/Spatial.java:47`
- `Spatial.setMin` — `org/h2/mvstore/rtree/Spatial.java:31`

### `SpatialDataType` — `org/h2/mvstore/rtree/SpatialDataType.java:20`

- `SpatialDataType.compare` — `org/h2/mvstore/rtree/SpatialDataType.java:51`
- `SpatialDataType.contains` — `org/h2/mvstore/rtree/SpatialDataType.java:240`
- `SpatialDataType.createStorage` — `org/h2/mvstore/rtree/SpatialDataType.java:46`
- `SpatialDataType.equals` — `org/h2/mvstore/rtree/SpatialDataType.java:71`
- `SpatialDataType.getAreaIncrease` — `org/h2/mvstore/rtree/SpatialDataType.java:179`
- `SpatialDataType.getExtremes` — `org/h2/mvstore/rtree/SpatialDataType.java:292`
- `SpatialDataType.getMemory` — `org/h2/mvstore/rtree/SpatialDataType.java:81`
- `SpatialDataType.increaseBounds` — `org/h2/mvstore/rtree/SpatialDataType.java:156`
- `SpatialDataType.isInside` — `org/h2/mvstore/rtree/SpatialDataType.java:259`
- `SpatialDataType.isOverlap` — `org/h2/mvstore/rtree/SpatialDataType.java:138`
- `SpatialDataType.read` — `org/h2/mvstore/rtree/SpatialDataType.java:109`
- `SpatialDataType.write` — `org/h2/mvstore/rtree/SpatialDataType.java:86`

## org.h2.mvstore.tx

### `BitSetHelper` — `org/h2/mvstore/tx/BitSetHelper.java:15`

- `BitSetHelper.flip` — `org/h2/mvstore/tx/BitSetHelper.java:29`
- `BitSetHelper.get` — `org/h2/mvstore/tx/BitSetHelper.java:24`
- `BitSetHelper.length` — `org/h2/mvstore/tx/BitSetHelper.java:77`
- `BitSetHelper.nextClearBit` — `org/h2/mvstore/tx/BitSetHelper.java:58`
- `BitSetHelper.nextSetBit` — `org/h2/mvstore/tx/BitSetHelper.java:39`

### `Transaction` — `org/h2/mvstore/tx/Transaction.java:25`

- `Transaction.allowNonRepeatableRead` — `org/h2/mvstore/tx/Transaction.java:326`
- `Transaction.commit` — `org/h2/mvstore/tx/Transaction.java:500`
- `Transaction.getBlockerId` — `org/h2/mvstore/tx/Transaction.java:286`
- `Transaction.getChanges` — `org/h2/mvstore/tx/Transaction.java:609`
- `Transaction.getId` — `org/h2/mvstore/tx/Transaction.java:200`
- `Transaction.getIsolationLevel` — `org/h2/mvstore/tx/Transaction.java:314`
- `Transaction.getName` — `org/h2/mvstore/tx/Transaction.java:282`
- `Transaction.getSequenceNum` — `org/h2/mvstore/tx/Transaction.java:204`
- `Transaction.getStatus` — `org/h2/mvstore/tx/Transaction.java:208`
- `Transaction.hasChanges` — `org/h2/mvstore/tx/Transaction.java:272`
- `Transaction.hasStatementDependencies` — `org/h2/mvstore/tx/Transaction.java:305`
- `Transaction.markStatementEnd` — `org/h2/mvstore/tx/Transaction.java:373`
- `Transaction.markStatementStart` — `org/h2/mvstore/tx/Transaction.java:337`
- `Transaction.openMap` — `org/h2/mvstore/tx/Transaction.java:447`
- `Transaction.openMapX` — `org/h2/mvstore/tx/Transaction.java:477`
- `Transaction.prepare` — `org/h2/mvstore/tx/Transaction.java:492`
- `Transaction.removeMap` — `org/h2/mvstore/tx/Transaction.java:806`
- `Transaction.rollback` — `org/h2/mvstore/tx/Transaction.java:569`
- `Transaction.rollbackToSavepoint` — `org/h2/mvstore/tx/Transaction.java:544`
- `Transaction.setName` — `org/h2/mvstore/tx/Transaction.java:276`
- `Transaction.setSavepoint` — `org/h2/mvstore/tx/Transaction.java:296`
- `Transaction.setTimeoutMillis` — `org/h2/mvstore/tx/Transaction.java:618`
- `Transaction.toString` — `org/h2/mvstore/tx/Transaction.java:811`
- `Transaction.waitFor` — `org/h2/mvstore/tx/Transaction.java:677`

### `TransactionMap` — `org/h2/mvstore/tx/TransactionMap.java:41`

- `TransactionMap.append` — `org/h2/mvstore/tx/TransactionMap.java:295`
- `TransactionMap.ceilingEntry` — `org/h2/mvstore/tx/TransactionMap.java:734`
- `TransactionMap.ceilingKey` — `org/h2/mvstore/tx/TransactionMap.java:745`
- `TransactionMap.clear` — `org/h2/mvstore/tx/TransactionMap.java:641`
- `TransactionMap.contains` — `org/h2/mvstore/tx/TransactionMap.java:662`
- `TransactionMap.containsKey` — `org/h2/mvstore/tx/TransactionMap.java:591`
- `TransactionMap.entryIterator` — `org/h2/mvstore/tx/TransactionMap.java:873`
- `TransactionMap.entrySet` — `org/h2/mvstore/tx/TransactionMap.java:648`
- `TransactionMap.fetchNext` — `org/h2/mvstore/tx/TransactionMap.java:934`
- `TransactionMap.firstEntry` — `org/h2/mvstore/tx/TransactionMap.java:674`
- `TransactionMap.firstKey` — `org/h2/mvstore/tx/TransactionMap.java:683`
- `TransactionMap.floorEntry` — `org/h2/mvstore/tx/TransactionMap.java:756`
- `TransactionMap.floorKey` — `org/h2/mvstore/tx/TransactionMap.java:767`
- `TransactionMap.get` — `org/h2/mvstore/tx/TransactionMap.java:455`
- `TransactionMap.getFromSnapshot` — `org/h2/mvstore/tx/TransactionMap.java:466`
- `TransactionMap.getImmediate` — `org/h2/mvstore/tx/TransactionMap.java:522`
- `TransactionMap.getInstance` — `org/h2/mvstore/tx/TransactionMap.java:97`
- `TransactionMap.getKeyType` — `org/h2/mvstore/tx/TransactionMap.java:910`
- `TransactionMap.getTransaction` — `org/h2/mvstore/tx/TransactionMap.java:906`
- `TransactionMap.hasNext` — `org/h2/mvstore/tx/TransactionMap.java:1157`
- `TransactionMap.higherEntry` — `org/h2/mvstore/tx/TransactionMap.java:712`
- `TransactionMap.higherKey` — `org/h2/mvstore/tx/TransactionMap.java:723`
- `TransactionMap.isClosed` — `org/h2/mvstore/tx/TransactionMap.java:633`
- `TransactionMap.isDeletedByCurrentTransaction` — `org/h2/mvstore/tx/TransactionMap.java:601`

### `TransactionStore` — `org/h2/mvstore/tx/TransactionStore.java:41`

- `TransactionStore.begin` — `org/h2/mvstore/tx/TransactionStore.java:468`
- `TransactionStore.close` — `org/h2/mvstore/tx/TransactionStore.java:449`
- `TransactionStore.closeImmediately` — `org/h2/mvstore/tx/TransactionStore.java:459`
- `TransactionStore.create` — `org/h2/mvstore/tx/TransactionStore.java:988`
- `TransactionStore.endLeftoverTransactions` — `org/h2/mvstore/tx/TransactionStore.java:310`
- `TransactionStore.getOpenTransactions` — `org/h2/mvstore/tx/TransactionStore.java:416`
- `TransactionStore.getType` — `org/h2/mvstore/tx/TransactionStore.java:1064`
- `TransactionStore.hasMap` — `org/h2/mvstore/tx/TransactionStore.java:346`
- `TransactionStore.hasNext` — `org/h2/mvstore/tx/TransactionStore.java:893`
- `TransactionStore.init` — `org/h2/mvstore/tx/TransactionStore.java:200`
- `TransactionStore.isTransactionClosed` — `org/h2/mvstore/tx/TransactionStore.java:298`
- `TransactionStore.next` — `org/h2/mvstore/tx/TransactionStore.java:901`
- `TransactionStore.onRollback` — `org/h2/mvstore/tx/TransactionStore.java:957`
- `TransactionStore.openMap` — `org/h2/mvstore/tx/TransactionStore.java:673`
- `TransactionStore.setMaxTransactionId` — `org/h2/mvstore/tx/TransactionStore.java:334`

### `VersionedValueType` — `org/h2/mvstore/tx/VersionedValueType.java:24`

- `VersionedValueType.compare` — `org/h2/mvstore/tx/VersionedValueType.java:183`
- `VersionedValueType.create` — `org/h2/mvstore/tx/VersionedValueType.java:195`
- `VersionedValueType.createStorage` — `org/h2/mvstore/tx/VersionedValueType.java:36`
- `VersionedValueType.equals` — `org/h2/mvstore/tx/VersionedValueType.java:162`
- `VersionedValueType.getFactory` — `org/h2/mvstore/tx/VersionedValueType.java:188`
- `VersionedValueType.getMemory` — `org/h2/mvstore/tx/VersionedValueType.java:41`
- `VersionedValueType.hashCode` — `org/h2/mvstore/tx/VersionedValueType.java:173`
- `VersionedValueType.read` — `org/h2/mvstore/tx/VersionedValueType.java:56`
- `VersionedValueType.save` — `org/h2/mvstore/tx/VersionedValueType.java:178`
- `VersionedValueType.write` — `org/h2/mvstore/tx/VersionedValueType.java:102`

## org.h2.mvstore.type

### `BasicDataType` — `org/h2/mvstore/type/BasicDataType.java:17`

- `BasicDataType.binarySearch` — `org/h2/mvstore/type/BasicDataType.java:39`
- `BasicDataType.compare` — `org/h2/mvstore/type/BasicDataType.java:29`
- `BasicDataType.equals` — `org/h2/mvstore/type/BasicDataType.java:84`
- `BasicDataType.getMemory` — `org/h2/mvstore/type/BasicDataType.java:20`
- `BasicDataType.hashCode` — `org/h2/mvstore/type/BasicDataType.java:79`
- `BasicDataType.isMemoryEstimationAllowed` — `org/h2/mvstore/type/BasicDataType.java:34`
- `BasicDataType.read` — `org/h2/mvstore/type/BasicDataType.java:26`
- `BasicDataType.write` — `org/h2/mvstore/type/BasicDataType.java:23`

### `ByteArrayDataType` — `org/h2/mvstore/type/ByteArrayDataType.java:18`

- `ByteArrayDataType.compare` — `org/h2/mvstore/type/ByteArrayDataType.java:49`
- `ByteArrayDataType.createStorage` — `org/h2/mvstore/type/ByteArrayDataType.java:44`
- `ByteArrayDataType.getMemory` — `org/h2/mvstore/type/ByteArrayDataType.java:25`
- `ByteArrayDataType.read` — `org/h2/mvstore/type/ByteArrayDataType.java:36`
- `ByteArrayDataType.write` — `org/h2/mvstore/type/ByteArrayDataType.java:30`

### `DataType` — `org/h2/mvstore/type/DataType.java:16`

- `DataType.binarySearch` — `org/h2/mvstore/type/DataType.java:37`
- `DataType.compare` — `org/h2/mvstore/type/DataType.java:27`
- `DataType.createStorage` — `org/h2/mvstore/type/DataType.java:93`
- `DataType.getMemory` — `org/h2/mvstore/type/DataType.java:45`
- `DataType.isMemoryEstimationAllowed` — `org/h2/mvstore/type/DataType.java:51`
- `DataType.read` — `org/h2/mvstore/type/DataType.java:76`
- `DataType.write` — `org/h2/mvstore/type/DataType.java:59`

### `IntegerDataType` — `org/h2/mvstore/type/IntegerDataType.java:21`

- `IntegerDataType.binarySearch` — `org/h2/mvstore/type/IntegerDataType.java:55`
- `IntegerDataType.compare` — `org/h2/mvstore/type/IntegerDataType.java:50`
- `IntegerDataType.createStorage` — `org/h2/mvstore/type/IntegerDataType.java:45`
- `IntegerDataType.getMemory` — `org/h2/mvstore/type/IntegerDataType.java:30`
- `IntegerDataType.read` — `org/h2/mvstore/type/IntegerDataType.java:40`
- `IntegerDataType.write` — `org/h2/mvstore/type/IntegerDataType.java:35`

### `LongDataType` — `org/h2/mvstore/type/LongDataType.java:20`

- `LongDataType.binarySearch` — `org/h2/mvstore/type/LongDataType.java:54`
- `LongDataType.compare` — `org/h2/mvstore/type/LongDataType.java:49`
- `LongDataType.createStorage` — `org/h2/mvstore/type/LongDataType.java:44`
- `LongDataType.getMemory` — `org/h2/mvstore/type/LongDataType.java:29`
- `LongDataType.read` — `org/h2/mvstore/type/LongDataType.java:39`
- `LongDataType.write` — `org/h2/mvstore/type/LongDataType.java:34`

### `MetaType` — `org/h2/mvstore/type/MetaType.java:23`

- `MetaType.compare` — `org/h2/mvstore/type/MetaType.java:35`
- `MetaType.createStorage` — `org/h2/mvstore/type/MetaType.java:108`
- `MetaType.getMemory` — `org/h2/mvstore/type/MetaType.java:40`
- `MetaType.read` — `org/h2/mvstore/type/MetaType.java:67`
- `MetaType.write` — `org/h2/mvstore/type/MetaType.java:46`

### `ObjectDataType` — `org/h2/mvstore/type/ObjectDataType.java:30`

- `ObjectDataType.compare` — `org/h2/mvstore/type/ObjectDataType.java:128`
- `ObjectDataType.compareNotNull` — `org/h2/mvstore/type/ObjectDataType.java:402`
- `ObjectDataType.createStorage` — `org/h2/mvstore/type/ObjectDataType.java:123`
- `ObjectDataType.deserialize` — `org/h2/mvstore/type/ObjectDataType.java:375`
- `ObjectDataType.getMemory` — `org/h2/mvstore/type/ObjectDataType.java:138`
- `ObjectDataType.read` — `org/h2/mvstore/type/ObjectDataType.java:197`
- `ObjectDataType.serialize` — `org/h2/mvstore/type/ObjectDataType.java:357`
- `ObjectDataType.write` — `org/h2/mvstore/type/ObjectDataType.java:143`

### `StatefulDataType` — `org/h2/mvstore/type/StatefulDataType.java:19`

- `StatefulDataType.create` — `org/h2/mvstore/type/StatefulDataType.java:45`
- `StatefulDataType.getFactory` — `org/h2/mvstore/type/StatefulDataType.java:29`
- `StatefulDataType.save` — `org/h2/mvstore/type/StatefulDataType.java:27`

### `StringDataType` — `org/h2/mvstore/type/StringDataType.java:15`

- `StringDataType.binarySearch` — `org/h2/mvstore/type/StringDataType.java:32`
- `StringDataType.compare` — `org/h2/mvstore/type/StringDataType.java:27`
- `StringDataType.createStorage` — `org/h2/mvstore/type/StringDataType.java:22`
- `StringDataType.getMemory` — `org/h2/mvstore/type/StringDataType.java:57`
- `StringDataType.read` — `org/h2/mvstore/type/StringDataType.java:62`
- `StringDataType.write` — `org/h2/mvstore/type/StringDataType.java:67`

## org.h2.result

### `BatchResult` — `org/h2/result/BatchResult.java:14`

- `BatchResult.getExceptions` — `org/h2/result/BatchResult.java:36`
- `BatchResult.getGeneratedKeys` — `org/h2/result/BatchResult.java:32`
- `BatchResult.getUpdateCounts` — `org/h2/result/BatchResult.java:28`

### `DefaultRow` — `org/h2/result/DefaultRow.java:15`

- `DefaultRow.copyFrom` — `org/h2/result/DefaultRow.java:110`
- `DefaultRow.getColumnCount` — `org/h2/result/DefaultRow.java:59`
- `DefaultRow.getMemory` — `org/h2/result/DefaultRow.java:64`
- `DefaultRow.getValue` — `org/h2/result/DefaultRow.java:45`
- `DefaultRow.getValueList` — `org/h2/result/DefaultRow.java:100`
- `DefaultRow.hasSharedData` — `org/h2/result/DefaultRow.java:105`
- `DefaultRow.setValue` — `org/h2/result/DefaultRow.java:50`
- `DefaultRow.toString` — `org/h2/result/DefaultRow.java:72`

### `FetchedResult` — `org/h2/result/FetchedResult.java:14`

- `FetchedResult.createShallowCopy` — `org/h2/result/FetchedResult.java:64`
- `FetchedResult.currentRow` — `org/h2/result/FetchedResult.java:28`
- `FetchedResult.getRowId` — `org/h2/result/FetchedResult.java:54`
- `FetchedResult.isAfterLast` — `org/h2/result/FetchedResult.java:49`
- `FetchedResult.needToClose` — `org/h2/result/FetchedResult.java:59`
- `FetchedResult.next` — `org/h2/result/FetchedResult.java:33`

### `LazyResult` — `org/h2/result/LazyResult.java:19`

- `LazyResult.close` — `org/h2/result/LazyResult.java:110`
- `LazyResult.getAlias` — `org/h2/result/LazyResult.java:115`
- `LazyResult.getColumnName` — `org/h2/result/LazyResult.java:130`
- `LazyResult.getColumnType` — `org/h2/result/LazyResult.java:135`
- `LazyResult.getFetchSize` — `org/h2/result/LazyResult.java:155`
- `LazyResult.getNullable` — `org/h2/result/LazyResult.java:145`
- `LazyResult.getRowCount` — `org/h2/result/LazyResult.java:100`
- `LazyResult.getSchemaName` — `org/h2/result/LazyResult.java:120`
- `LazyResult.getTableName` — `org/h2/result/LazyResult.java:125`
- `LazyResult.hasNext` — `org/h2/result/LazyResult.java:73`
- `LazyResult.isClosed` — `org/h2/result/LazyResult.java:105`
- `LazyResult.isIdentity` — `org/h2/result/LazyResult.java:140`
- `LazyResult.isLazy` — `org/h2/result/LazyResult.java:36`
- `LazyResult.reset` — `org/h2/result/LazyResult.java:41`
- `LazyResult.setFetchSize` — `org/h2/result/LazyResult.java:150`
- `LazyResult.setLimit` — `org/h2/result/LazyResult.java:31`
- `LazyResult.skip` — `org/h2/result/LazyResult.java:56`

### `LocalResult` — `org/h2/result/LocalResult.java:35`

- `LocalResult.addRow` — `org/h2/result/LocalResult.java:420`
- `LocalResult.addRowForTable` — `org/h2/result/LocalResult.java:404`
- `LocalResult.close` — `org/h2/result/LocalResult.java:631`
- `LocalResult.containsDistinct` — `org/h2/result/LocalResult.java:249`
- `LocalResult.containsNull` — `org/h2/result/LocalResult.java:271`
- `LocalResult.createShallowCopy` — `org/h2/result/LocalResult.java:159`
- `LocalResult.currentRow` — `org/h2/result/LocalResult.java:332`
- `LocalResult.currentRowForTable` — `org/h2/result/LocalResult.java:322`
- `LocalResult.done` — `org/h2/result/LocalResult.java:468`
- `LocalResult.forTable` — `org/h2/result/LocalResult.java:46`
- `LocalResult.getAlias` — `org/h2/result/LocalResult.java:640`
- `LocalResult.getColumnName` — `org/h2/result/LocalResult.java:655`
- `LocalResult.getColumnType` — `org/h2/result/LocalResult.java:660`
- `LocalResult.getFetchSize` — `org/h2/result/LocalResult.java:700`
- `LocalResult.getNullable` — `org/h2/result/LocalResult.java:665`
- `LocalResult.getRowCount` — `org/h2/result/LocalResult.java:582`
- `LocalResult.getRowId` — `org/h2/result/LocalResult.java:354`
- `LocalResult.getSchemaName` — `org/h2/result/LocalResult.java:650`
- `LocalResult.getTableName` — `org/h2/result/LocalResult.java:645`
- `LocalResult.getVisibleColumnCount` — `org/h2/result/LocalResult.java:461`
- `LocalResult.hasNext` — `org/h2/result/LocalResult.java:592`
- `LocalResult.isAfterLast` — `org/h2/result/LocalResult.java:359`
- `LocalResult.isClosed` — `org/h2/result/LocalResult.java:695`
- `LocalResult.isIdentity` — `org/h2/result/LocalResult.java:670`

### `MergedResult` — `org/h2/result/MergedResult.java:24`

- `MergedResult.add` — `org/h2/result/MergedResult.java:35`
- `MergedResult.getResult` — `org/h2/result/MergedResult.java:68`
- `MergedResult.toString` — `org/h2/result/MergedResult.java:84`

### `ResultColumn` — `org/h2/result/ResultColumn.java:17`

- `ResultColumn.writeColumn` — `org/h2/result/ResultColumn.java:80`

### `ResultExternal` — `org/h2/result/ResultExternal.java:15`

- `ResultExternal.addRow` — `org/h2/result/ResultExternal.java:35`
- `ResultExternal.addRows` — `org/h2/result/ResultExternal.java:43`
- `ResultExternal.close` — `org/h2/result/ResultExternal.java:48`
- `ResultExternal.contains` — `org/h2/result/ResultExternal.java:65`
- `ResultExternal.createShallowCopy` — `org/h2/result/ResultExternal.java:72`
- `ResultExternal.next` — `org/h2/result/ResultExternal.java:27`
- `ResultExternal.removeRow` — `org/h2/result/ResultExternal.java:57`
- `ResultExternal.reset` — `org/h2/result/ResultExternal.java:20`

### `ResultInterface` — `org/h2/result/ResultInterface.java:16`

- `ResultInterface.close` — `org/h2/result/ResultInterface.java:87`
- `ResultInterface.createShallowCopy` — `org/h2/result/ResultInterface.java:180`
- `ResultInterface.currentRow` — `org/h2/result/ResultInterface.java:29`
- `ResultInterface.getAlias` — `org/h2/result/ResultInterface.java:95`
- `ResultInterface.getColumnName` — `org/h2/result/ResultInterface.java:119`
- `ResultInterface.getColumnType` — `org/h2/result/ResultInterface.java:127`
- `ResultInterface.getFetchSize` — `org/h2/result/ResultInterface.java:157`
- `ResultInterface.getNullable` — `org/h2/result/ResultInterface.java:143`
- `ResultInterface.getRowCount` — `org/h2/result/ResultInterface.java:66`
- `ResultInterface.getRowId` — `org/h2/result/ResultInterface.java:44`
- `ResultInterface.getSchemaName` — `org/h2/result/ResultInterface.java:103`
- `ResultInterface.getTableName` — `org/h2/result/ResultInterface.java:111`
- `ResultInterface.getVisibleColumnCount` — `org/h2/result/ResultInterface.java:59`
- `ResultInterface.hasNext` — `org/h2/result/ResultInterface.java:73`
- `ResultInterface.isAfterLast` — `org/h2/result/ResultInterface.java:51`
- `ResultInterface.isClosed` — `org/h2/result/ResultInterface.java:171`
- `ResultInterface.isIdentity` — `org/h2/result/ResultInterface.java:135`
- `ResultInterface.isLazy` — `org/h2/result/ResultInterface.java:164`
- `ResultInterface.needToClose` — `org/h2/result/ResultInterface.java:81`
- `ResultInterface.next` — `org/h2/result/ResultInterface.java:36`
- `ResultInterface.reset` — `org/h2/result/ResultInterface.java:22`
- `ResultInterface.setFetchSize` — `org/h2/result/ResultInterface.java:150`

### `ResultRemote` — `org/h2/result/ResultRemote.java:25`

- `ResultRemote.close` — `org/h2/result/ResultRemote.java:191`
- `ResultRemote.getAlias` — `org/h2/result/ResultRemote.java:76`
- `ResultRemote.getColumnName` — `org/h2/result/ResultRemote.java:91`
- `ResultRemote.getColumnType` — `org/h2/result/ResultRemote.java:96`
- `ResultRemote.getFetchSize` — `org/h2/result/ResultRemote.java:272`
- `ResultRemote.getNullable` — `org/h2/result/ResultRemote.java:106`
- `ResultRemote.getRowCount` — `org/h2/result/ResultRemote.java:143`
- `ResultRemote.getSchemaName` — `org/h2/result/ResultRemote.java:81`
- `ResultRemote.getTableName` — `org/h2/result/ResultRemote.java:86`
- `ResultRemote.getVisibleColumnCount` — `org/h2/result/ResultRemote.java:138`
- `ResultRemote.hasNext` — `org/h2/result/ResultRemote.java:151`
- `ResultRemote.isClosed` — `org/h2/result/ResultRemote.java:282`
- `ResultRemote.isIdentity` — `org/h2/result/ResultRemote.java:101`
- `ResultRemote.isLazy` — `org/h2/result/ResultRemote.java:71`
- `ResultRemote.reset` — `org/h2/result/ResultRemote.java:111`
- `ResultRemote.setFetchSize` — `org/h2/result/ResultRemote.java:277`
- `ResultRemote.toString` — `org/h2/result/ResultRemote.java:267`

### `ResultTarget` — `org/h2/result/ResultTarget.java:13`

- `ResultTarget.addRow` — `org/h2/result/ResultTarget.java:20`
- `ResultTarget.getRowCount` — `org/h2/result/ResultTarget.java:27`
- `ResultTarget.limitsWereApplied` — `org/h2/result/ResultTarget.java:34`

### `ResultWithGeneratedKeys` — `org/h2/result/ResultWithGeneratedKeys.java:11`

- `ResultWithGeneratedKeys.getGeneratedKeys` — `org/h2/result/ResultWithGeneratedKeys.java:32`
- `ResultWithGeneratedKeys.getUpdateCount` — `org/h2/result/ResultWithGeneratedKeys.java:68`
- `ResultWithGeneratedKeys.of` — `org/h2/result/ResultWithGeneratedKeys.java:44`

### `ResultWithPaddedStrings` — `org/h2/result/ResultWithPaddedStrings.java:18`

- `ResultWithPaddedStrings.close` — `org/h2/result/ResultWithPaddedStrings.java:128`
- `ResultWithPaddedStrings.createShallowCopy` — `org/h2/result/ResultWithPaddedStrings.java:188`
- `ResultWithPaddedStrings.currentRow` — `org/h2/result/ResultWithPaddedStrings.java:56`
- `ResultWithPaddedStrings.get` — `org/h2/result/ResultWithPaddedStrings.java:30`
- `ResultWithPaddedStrings.getAlias` — `org/h2/result/ResultWithPaddedStrings.java:133`
- `ResultWithPaddedStrings.getColumnName` — `org/h2/result/ResultWithPaddedStrings.java:148`
- `ResultWithPaddedStrings.getColumnType` — `org/h2/result/ResultWithPaddedStrings.java:153`
- `ResultWithPaddedStrings.getFetchSize` — `org/h2/result/ResultWithPaddedStrings.java:173`
- `ResultWithPaddedStrings.getNullable` — `org/h2/result/ResultWithPaddedStrings.java:163`
- `ResultWithPaddedStrings.getRowCount` — `org/h2/result/ResultWithPaddedStrings.java:113`
- `ResultWithPaddedStrings.getRowId` — `org/h2/result/ResultWithPaddedStrings.java:98`
- `ResultWithPaddedStrings.getSchemaName` — `org/h2/result/ResultWithPaddedStrings.java:138`
- `ResultWithPaddedStrings.getTableName` — `org/h2/result/ResultWithPaddedStrings.java:143`
- `ResultWithPaddedStrings.getVisibleColumnCount` — `org/h2/result/ResultWithPaddedStrings.java:108`
- `ResultWithPaddedStrings.hasNext` — `org/h2/result/ResultWithPaddedStrings.java:118`
- `ResultWithPaddedStrings.isAfterLast` — `org/h2/result/ResultWithPaddedStrings.java:103`
- `ResultWithPaddedStrings.isClosed` — `org/h2/result/ResultWithPaddedStrings.java:183`
- `ResultWithPaddedStrings.isIdentity` — `org/h2/result/ResultWithPaddedStrings.java:158`
- `ResultWithPaddedStrings.isLazy` — `org/h2/result/ResultWithPaddedStrings.java:178`
- `ResultWithPaddedStrings.needToClose` — `org/h2/result/ResultWithPaddedStrings.java:123`
- `ResultWithPaddedStrings.next` — `org/h2/result/ResultWithPaddedStrings.java:93`
- `ResultWithPaddedStrings.reset` — `org/h2/result/ResultWithPaddedStrings.java:51`
- `ResultWithPaddedStrings.setFetchSize` — `org/h2/result/ResultWithPaddedStrings.java:168`

### `Row` — `org/h2/result/Row.java:15`

- `Row.get` — `org/h2/result/Row.java:24`
- `Row.getValueList` — `org/h2/result/Row.java:47`
- `Row.hasSameValues` — `org/h2/result/Row.java:57`
- `Row.hasSharedData` — `org/h2/result/Row.java:73`

### `RowFactory` — `org/h2/result/RowFactory.java:23`

- `RowFactory.createRow` — `org/h2/result/RowFactory.java:60`
- `RowFactory.createRowFactory` — `org/h2/result/RowFactory.java:48`
- `RowFactory.getColumnCount` — `org/h2/result/RowFactory.java:75`
- `RowFactory.getColumnTypes` — `org/h2/result/RowFactory.java:73`
- `RowFactory.getDefaultRowFactory` — `org/h2/result/RowFactory.java:29`
- `RowFactory.getIndexes` — `org/h2/result/RowFactory.java:71`
- `RowFactory.getRowDataType` — `org/h2/result/RowFactory.java:69`
- `RowFactory.getRowFactory` — `org/h2/result/RowFactory.java:33`

### `SearchRow` — `org/h2/result/SearchRow.java:18`

- `SearchRow.compareTypeSafe` — `org/h2/result/SearchRow.java:143`
- `SearchRow.copyFrom` — `org/h2/result/SearchRow.java:103`
- `SearchRow.equals` — `org/h2/result/SearchRow.java:138`
- `SearchRow.getColumnCount` — `org/h2/result/SearchRow.java:46`
- `SearchRow.getKey` — `org/h2/result/SearchRow.java:87`
- `SearchRow.getMemory` — `org/h2/result/SearchRow.java:97`
- `SearchRow.getSQL` — `org/h2/result/SearchRow.java:116`
- `SearchRow.getString` — `org/h2/result/SearchRow.java:128`
- `SearchRow.getType` — `org/h2/result/SearchRow.java:106`
- `SearchRow.getValue` — `org/h2/result/SearchRow.java:63`
- `SearchRow.getValueType` — `org/h2/result/SearchRow.java:111`
- `SearchRow.hashCode` — `org/h2/result/SearchRow.java:133`
- `SearchRow.isNull` — `org/h2/result/SearchRow.java:53`
- `SearchRow.setKey` — `org/h2/result/SearchRow.java:78`
- `SearchRow.setValue` — `org/h2/result/SearchRow.java:71`

### `SimpleResult` — `org/h2/result/SimpleResult.java:20`

- `SimpleResult.addColumn` — `org/h2/result/SimpleResult.java:126`
- `SimpleResult.addRow` — `org/h2/result/SimpleResult.java:168`
- `SimpleResult.close` — `org/h2/result/SimpleResult.java:223`
- `SimpleResult.createShallowCopy` — `org/h2/result/SimpleResult.java:283`
- `SimpleResult.currentRow` — `org/h2/result/SimpleResult.java:179`
- `SimpleResult.equals` — `org/h2/result/SimpleResult.java:54`
- `SimpleResult.getAlias` — `org/h2/result/SimpleResult.java:228`
- `SimpleResult.getColumnName` — `org/h2/result/SimpleResult.java:243`
- `SimpleResult.getColumnType` — `org/h2/result/SimpleResult.java:248`
- `SimpleResult.getFetchSize` — `org/h2/result/SimpleResult.java:268`
- `SimpleResult.getNullable` — `org/h2/result/SimpleResult.java:258`
- `SimpleResult.getRowCount` — `org/h2/result/SimpleResult.java:208`
- `SimpleResult.getRowId` — `org/h2/result/SimpleResult.java:193`
- `SimpleResult.getSchemaName` — `org/h2/result/SimpleResult.java:233`
- `SimpleResult.getTableName` — `org/h2/result/SimpleResult.java:238`
- `SimpleResult.getVisibleColumnCount` — `org/h2/result/SimpleResult.java:203`
- `SimpleResult.hasNext` — `org/h2/result/SimpleResult.java:213`
- `SimpleResult.hashCode` — `org/h2/result/SimpleResult.java:45`
- `SimpleResult.isAfterLast` — `org/h2/result/SimpleResult.java:198`
- `SimpleResult.isClosed` — `org/h2/result/SimpleResult.java:278`
- `SimpleResult.isIdentity` — `org/h2/result/SimpleResult.java:253`
- `SimpleResult.isLazy` — `org/h2/result/SimpleResult.java:273`
- `SimpleResult.limitsWereApplied` — `org/h2/result/SimpleResult.java:288`
- `SimpleResult.needToClose` — `org/h2/result/SimpleResult.java:218`

### `SimpleRowValue` — `org/h2/result/SimpleRowValue.java:16`

- `SimpleRowValue.copyFrom` — `org/h2/result/SimpleRowValue.java:70`
- `SimpleRowValue.getColumnCount` — `org/h2/result/SimpleRowValue.java:32`
- `SimpleRowValue.getMemory` — `org/h2/result/SimpleRowValue.java:60`
- `SimpleRowValue.getValue` — `org/h2/result/SimpleRowValue.java:37`
- `SimpleRowValue.isNull` — `org/h2/result/SimpleRowValue.java:65`
- `SimpleRowValue.setValue` — `org/h2/result/SimpleRowValue.java:45`
- `SimpleRowValue.toString` — `org/h2/result/SimpleRowValue.java:54`

### `SortOrder` — `org/h2/result/SortOrder.java:28`

- `SortOrder.addNullOrdering` — `org/h2/result/SortOrder.java:322`
- `SortOrder.compare` — `org/h2/result/SortOrder.java:172`
- `SortOrder.getColumn` — `org/h2/result/SortOrder.java:260`
- `SortOrder.getOrderList` — `org/h2/result/SortOrder.java:297`
- `SortOrder.getQueryColumnIndexes` — `org/h2/result/SortOrder.java:248`
- `SortOrder.getRowValueComparator` — `org/h2/result/SortOrder.java:339`
- `SortOrder.getSQL` — `org/h2/result/SortOrder.java:132`
- `SortOrder.getSortTypes` — `org/h2/result/SortOrder.java:288`
- `SortOrder.getSortTypesWithNullOrdering` — `org/h2/result/SortOrder.java:308`
- `SortOrder.inverse` — `org/h2/result/SortOrder.java:330`
- `SortOrder.ofSortTypes` — `org/h2/result/SortOrder.java:77`
- `SortOrder.setSession` — `org/h2/result/SortOrder.java:118`
- `SortOrder.sort` — `org/h2/result/SortOrder.java:214`
- `SortOrder.typeToString` — `org/h2/result/SortOrder.java:153`

### `Sparse` — `org/h2/result/Sparse.java:19`

- `Sparse.copyFrom` — `org/h2/result/Sparse.java:55`
- `Sparse.getColumnCount` — `org/h2/result/Sparse.java:30`
- `Sparse.getValue` — `org/h2/result/Sparse.java:35`
- `Sparse.setValue` — `org/h2/result/Sparse.java:44`

### `UpdatableRow` — `org/h2/result/UpdatableRow.java:32`

- `UpdatableRow.deleteRow` — `org/h2/result/UpdatableRow.java:257`
- `UpdatableRow.insertRow` — `org/h2/result/UpdatableRow.java:309`
- `UpdatableRow.isUpdatable` — `org/h2/result/UpdatableRow.java:147`
- `UpdatableRow.readRow` — `org/h2/result/UpdatableRow.java:232`
- `UpdatableRow.updateRow` — `org/h2/result/UpdatableRow.java:277`

## org.h2.schema

### `Constant` — `org/h2/schema/Constant.java:18`

- `Constant.getCreateSQL` — `org/h2/schema/Constant.java:28`
- `Constant.getType` — `org/h2/schema/Constant.java:35`
- `Constant.getValue` — `org/h2/schema/Constant.java:50`
- `Constant.removeChildrenAndResources` — `org/h2/schema/Constant.java:40`
- `Constant.setValue` — `org/h2/schema/Constant.java:45`

### `Domain` — `org/h2/schema/Domain.java:26`

- `Domain.addConstraint` — `org/h2/schema/Domain.java:162`
- `Domain.addDependencies` — `org/h2/schema/Domain.java:181`
- `Domain.checkConstraints` — `org/h2/schema/Domain.java:229`
- `Domain.getConstraints` — `org/h2/schema/Domain.java:171`
- `Domain.getCreateSQL` — `org/h2/schema/Domain.java:52`
- `Domain.getDataType` — `org/h2/schema/Domain.java:72`
- `Domain.getDefaultExpression` — `org/h2/schema/Domain.java:99`
- `Domain.getDefaultSQL` — `org/h2/schema/Domain.java:110`
- `Domain.getDomain` — `org/h2/schema/Domain.java:82`
- `Domain.getDropSQL` — `org/h2/schema/Domain.java:46`
- `Domain.getEffectiveDefaultExpression` — `org/h2/schema/Domain.java:104`
- `Domain.getEffectiveOnUpdateExpression` — `org/h2/schema/Domain.java:133`
- `Domain.getOnUpdateExpression` — `org/h2/schema/Domain.java:128`
- `Domain.getOnUpdateSQL` — `org/h2/schema/Domain.java:139`
- `Domain.getType` — `org/h2/schema/Domain.java:208`
- `Domain.prepareExpressions` — `org/h2/schema/Domain.java:145`
- `Domain.removeChildrenAndResources` — `org/h2/schema/Domain.java:213`
- `Domain.removeConstraint` — `org/h2/schema/Domain.java:201`
- `Domain.setDataType` — `org/h2/schema/Domain.java:68`
- `Domain.setDefaultExpression` — `org/h2/schema/Domain.java:87`
- `Domain.setDomain` — `org/h2/schema/Domain.java:77`
- `Domain.setOnUpdateExpression` — `org/h2/schema/Domain.java:116`

### `FunctionAlias` — `org/h2/schema/FunctionAlias.java:50`

- `FunctionAlias.compareTo` — `org/h2/schema/FunctionAlias.java:546`
- `FunctionAlias.findJavaMethod` — `org/h2/schema/FunctionAlias.java:243`
- `FunctionAlias.getColumnClasses` — `org/h2/schema/FunctionAlias.java:522`
- `FunctionAlias.getCreateSQL` — `org/h2/schema/FunctionAlias.java:208`
- `FunctionAlias.getDataType` — `org/h2/schema/FunctionAlias.java:533`
- `FunctionAlias.getDropSQL` — `org/h2/schema/FunctionAlias.java:203`
- `FunctionAlias.getJavaMethodName` — `org/h2/schema/FunctionAlias.java:257`
- `FunctionAlias.getJavaMethods` — `org/h2/schema/FunctionAlias.java:266`
- `FunctionAlias.getParameterCount` — `org/h2/schema/FunctionAlias.java:537`
- `FunctionAlias.getSource` — `org/h2/schema/FunctionAlias.java:279`
- `FunctionAlias.getTableValue` — `org/h2/schema/FunctionAlias.java:362`
- `FunctionAlias.getType` — `org/h2/schema/FunctionAlias.java:223`
- `FunctionAlias.getValue` — `org/h2/schema/FunctionAlias.java:344`
- `FunctionAlias.hasConnectionParam` — `org/h2/schema/FunctionAlias.java:331`
- `FunctionAlias.isDeterministic` — `org/h2/schema/FunctionAlias.java:275`
- `FunctionAlias.isVarArgs` — `org/h2/schema/FunctionAlias.java:541`
- `FunctionAlias.newInstance` — `org/h2/schema/FunctionAlias.java:71`
- `FunctionAlias.newInstanceFromSource` — `org/h2/schema/FunctionAlias.java:97`
- `FunctionAlias.removeChildrenAndResources` — `org/h2/schema/FunctionAlias.java:228`
- `FunctionAlias.resultSetToResult` — `org/h2/schema/FunctionAlias.java:382`
- `FunctionAlias.setDeterministic` — `org/h2/schema/FunctionAlias.java:271`
- `FunctionAlias.toString` — `org/h2/schema/FunctionAlias.java:322`

### `InformationSchema` — `org/h2/schema/InformationSchema.java:23`


### `MetaSchema` — `org/h2/schema/MetaSchema.java:20`

- `MetaSchema.findTableOrView` — `org/h2/schema/MetaSchema.java:39`
- `MetaSchema.getAllTablesAndViews` — `org/h2/schema/MetaSchema.java:49`
- `MetaSchema.getTableOrView` — `org/h2/schema/MetaSchema.java:65`
- `MetaSchema.getTableOrViewByName` — `org/h2/schema/MetaSchema.java:75`
- `MetaSchema.isEmpty` — `org/h2/schema/MetaSchema.java:93`

### `Schema` — `org/h2/schema/Schema.java:39`

- `Schema.add` — `org/h2/schema/Schema.java:267`
- `Schema.canDrop` — `org/h2/schema/Schema.java:92`
- `Schema.createSynonym` — `org/h2/schema/Schema.java:814`
- `Schema.createTable` — `org/h2/schema/Schema.java:786`
- `Schema.createTableLink` — `org/h2/schema/Schema.java:837`
- `Schema.findAggregate` — `org/h2/schema/Schema.java:467`
- `Schema.findConstant` — `org/h2/schema/Schema.java:444`
- `Schema.findConstraint` — `org/h2/schema/Schema.java:429`
- `Schema.findDomain` — `org/h2/schema/Schema.java:379`
- `Schema.findFunction` — `org/h2/schema/Schema.java:455`
- `Schema.findFunctionOrAggregate` — `org/h2/schema/Schema.java:481`
- `Schema.findIndex` — `org/h2/schema/Schema.java:391`
- `Schema.findSequence` — `org/h2/schema/Schema.java:417`
- `Schema.findTableOrView` — `org/h2/schema/Schema.java:313`
- `Schema.findTrigger` — `org/h2/schema/Schema.java:406`
- `Schema.freeUniqueName` — `org/h2/schema/Schema.java:503`
- `Schema.getAll` — `org/h2/schema/Schema.java:685`
- `Schema.getAllConstants` — `org/h2/schema/Schema.java:721`
- `Schema.getAllConstraints` — `org/h2/schema/Schema.java:717`
- `Schema.getAllDomains` — `org/h2/schema/Schema.java:713`
- `Schema.getAllFunctionsAndAggregates` — `org/h2/schema/Schema.java:751`
- `Schema.getAllIndexes` — `org/h2/schema/Schema.java:743`
- `Schema.getAllSequences` — `org/h2/schema/Schema.java:725`
- `Schema.getAllSynonyms` — `org/h2/schema/Schema.java:747`

### `SchemaObject` — `org/h2/schema/SchemaObject.java:13`

- `SchemaObject.getSQL` — `org/h2/schema/SchemaObject.java:40`
- `SchemaObject.getSchema` — `org/h2/schema/SchemaObject.java:35`

### `Sequence` — `org/h2/schema/Sequence.java:22`

- `Sequence.close` — `org/h2/schema/Sequence.java:553`
- `Sequence.flush` — `org/h2/schema/Sequence.java:510`
- `Sequence.flushWithoutMargin` — `org/h2/schema/Sequence.java:498`
- `Sequence.getBaseValue` — `org/h2/schema/Sequence.java:568`
- `Sequence.getBelongsToTable` — `org/h2/schema/Sequence.java:297`
- `Sequence.getCacheSize` — `org/h2/schema/Sequence.java:581`
- `Sequence.getCreateSQL` — `org/h2/schema/Sequence.java:353`
- `Sequence.getCurrentValue` — `org/h2/schema/Sequence.java:573`
- `Sequence.getCycle` — `org/h2/schema/Sequence.java:339`
- `Sequence.getDataType` — `org/h2/schema/Sequence.java:301`
- `Sequence.getDefaultMaxValue` — `org/h2/schema/Sequence.java:289`
- `Sequence.getDefaultMinValue` — `org/h2/schema/Sequence.java:273`
- `Sequence.getDropSQL` — `org/h2/schema/Sequence.java:344`
- `Sequence.getEffectivePrecision` — `org/h2/schema/Sequence.java:305`
- `Sequence.getIncrement` — `org/h2/schema/Sequence.java:323`
- `Sequence.getMaxValue` — `org/h2/schema/Sequence.java:335`
- `Sequence.getMinValue` — `org/h2/schema/Sequence.java:331`
- `Sequence.getNext` — `org/h2/schema/Sequence.java:416`
- `Sequence.getSequenceOptionsSQL` — `org/h2/schema/Sequence.java:374`
- `Sequence.getStartValue` — `org/h2/schema/Sequence.java:327`
- `Sequence.getType` — `org/h2/schema/Sequence.java:558`
- `Sequence.isCycle` — `org/h2/schema/Sequence.java:50`
- `Sequence.modify` — `org/h2/schema/Sequence.java:159`
- `Sequence.removeChildrenAndResources` — `org/h2/schema/Sequence.java:563`

### `TriggerObject` — `org/h2/schema/TriggerObject.java:38`

- `TriggerObject.close` — `org/h2/schema/TriggerObject.java:527`
- `TriggerObject.fire` — `org/h2/schema/TriggerObject.java:166`
- `TriggerObject.fireRow` — `org/h2/schema/TriggerObject.java:220`
- `TriggerObject.getCreateSQL` — `org/h2/schema/TriggerObject.java:465`
- `TriggerObject.getCreateSQLForCopy` — `org/h2/schema/TriggerObject.java:394`
- `TriggerObject.getQueueSize` — `org/h2/schema/TriggerObject.java:373`
- `TriggerObject.getTable` — `org/h2/schema/TriggerObject.java:497`
- `TriggerObject.getTriggerClassName` — `org/h2/schema/TriggerObject.java:515`
- `TriggerObject.getTriggerSource` — `org/h2/schema/TriggerObject.java:519`
- `TriggerObject.getType` — `org/h2/schema/TriggerObject.java:470`
- `TriggerObject.getTypeMask` — `org/h2/schema/TriggerObject.java:348`
- `TriggerObject.getTypeNameList` — `org/h2/schema/TriggerObject.java:428`
- `TriggerObject.isBefore` — `org/h2/schema/TriggerObject.java:506`
- `TriggerObject.isInsteadOf` — `org/h2/schema/TriggerObject.java:68`
- `TriggerObject.isNoWait` — `org/h2/schema/TriggerObject.java:381`
- `TriggerObject.isOnRollback` — `org/h2/schema/TriggerObject.java:389`
- `TriggerObject.isRowBased` — `org/h2/schema/TriggerObject.java:365`
- `TriggerObject.isSelectTrigger` — `org/h2/schema/TriggerObject.java:538`
- `TriggerObject.removeChildrenAndResources` — `org/h2/schema/TriggerObject.java:475`
- `TriggerObject.setBefore` — `org/h2/schema/TriggerObject.java:64`
- `TriggerObject.setInsteadOf` — `org/h2/schema/TriggerObject.java:72`
- `TriggerObject.setNoWait` — `org/h2/schema/TriggerObject.java:377`
- `TriggerObject.setOnRollback` — `org/h2/schema/TriggerObject.java:385`
- `TriggerObject.setQueueSize` — `org/h2/schema/TriggerObject.java:369`

### `UserAggregate` — `org/h2/schema/UserAggregate.java:25`

- `UserAggregate.add` — `org/h2/schema/UserAggregate.java:109`
- `UserAggregate.getCreateSQL` — `org/h2/schema/UserAggregate.java:64`
- `UserAggregate.getDropSQL` — `org/h2/schema/UserAggregate.java:58`
- `UserAggregate.getInstance` — `org/h2/schema/UserAggregate.java:38`
- `UserAggregate.getInternalType` — `org/h2/schema/UserAggregate.java:100`
- `UserAggregate.getResult` — `org/h2/schema/UserAggregate.java:114`
- `UserAggregate.getType` — `org/h2/schema/UserAggregate.java:71`
- `UserAggregate.init` — `org/h2/schema/UserAggregate.java:95`
- `UserAggregate.removeChildrenAndResources` — `org/h2/schema/UserAggregate.java:76`

### `UserDefinedFunction` — `org/h2/schema/UserDefinedFunction.java:13`

- `UserDefinedFunction.checkRename` — `org/h2/schema/UserDefinedFunction.java:22`
- `UserDefinedFunction.getJavaClassName` — `org/h2/schema/UserDefinedFunction.java:26`

## org.h2.security

### `AES` — `org/h2/security/AES.java:14`

- `AES.decrypt` — `org/h2/security/AES.java:132`
- `AES.encrypt` — `org/h2/security/AES.java:125`
- `AES.getKeyLength` — `org/h2/security/AES.java:323`
- `AES.setKey` — `org/h2/security/AES.java:88`

### `BlockCipher` — `org/h2/security/BlockCipher.java:11`

- `BlockCipher.decrypt` — `org/h2/security/BlockCipher.java:44`
- `BlockCipher.encrypt` — `org/h2/security/BlockCipher.java:34`
- `BlockCipher.getKeyLength` — `org/h2/security/BlockCipher.java:51`
- `BlockCipher.setKey` — `org/h2/security/BlockCipher.java:24`

### `CipherFactory` — `org/h2/security/CipherFactory.java:44`

- `CipherFactory.createServerSocket` — `org/h2/security/CipherFactory.java:112`
- `CipherFactory.createSocket` — `org/h2/security/CipherFactory.java:90`
- `CipherFactory.getBlockCipher` — `org/h2/security/CipherFactory.java:70`
- `CipherFactory.getKeyStore` — `org/h2/security/CipherFactory.java:145`

### `Fog` — `org/h2/security/Fog.java:16`

- `Fog.decrypt` — `org/h2/security/Fog.java:28`
- `Fog.encrypt` — `org/h2/security/Fog.java:21`
- `Fog.getKeyLength` — `org/h2/security/Fog.java:67`
- `Fog.setKey` — `org/h2/security/Fog.java:72`

### `SHA256` — `org/h2/security/SHA256.java:21`

- `SHA256.getHMAC` — `org/h2/security/SHA256.java:80`
- `SHA256.getHash` — `org/h2/security/SHA256.java:143`
- `SHA256.getHashWithSalt` — `org/h2/security/SHA256.java:37`
- `SHA256.getKeyPasswordHash` — `org/h2/security/SHA256.java:56`
- `SHA256.getPBKDF2` — `org/h2/security/SHA256.java:107`

### `SHA3` — `org/h2/security/SHA3.java:17`

- `SHA3.getSha3_224` — `org/h2/security/SHA3.java:42`
- `SHA3.getSha3_256` — `org/h2/security/SHA3.java:51`
- `SHA3.getSha3_384` — `org/h2/security/SHA3.java:60`
- `SHA3.getSha3_512` — `org/h2/security/SHA3.java:69`

### `SecureFileStore` — `org/h2/security/SecureFileStore.java:20`

- `SecureFileStore.readFully` — `org/h2/security/SecureFileStore.java:81`
- `SecureFileStore.readFullyDirect` — `org/h2/security/SecureFileStore.java:75`
- `SecureFileStore.seek` — `org/h2/security/SecureFileStore.java:94`
- `SecureFileStore.write` — `org/h2/security/SecureFileStore.java:63`

### `XTEA` — `org/h2/security/XTEA.java:18`

- `XTEA.decrypt` — `org/h2/security/XTEA.java:59`
- `XTEA.encrypt` — `org/h2/security/XTEA.java:49`
- `XTEA.getKeyLength` — `org/h2/security/XTEA.java:147`
- `XTEA.setKey` — `org/h2/security/XTEA.java:27`

## org.h2.security.auth

### `AuthConfigException` — `org/h2/security/auth/AuthConfigException.java:12`


### `AuthenticationException` — `org/h2/security/auth/AuthenticationException.java:11`


### `AuthenticationInfo` — `org/h2/security/auth/AuthenticationInfo.java:14`

- `AuthenticationInfo.clean` — `org/h2/security/auth/AuthenticationInfo.java:83`
- `AuthenticationInfo.getConnectionInfo` — `org/h2/security/auth/AuthenticationInfo.java:48`
- `AuthenticationInfo.getFullyQualifiedName` — `org/h2/security/auth/AuthenticationInfo.java:52`
- `AuthenticationInfo.getNestedIdentity` — `org/h2/security/auth/AuthenticationInfo.java:65`
- `AuthenticationInfo.getPassword` — `org/h2/security/auth/AuthenticationInfo.java:44`
- `AuthenticationInfo.getRealm` — `org/h2/security/auth/AuthenticationInfo.java:40`
- `AuthenticationInfo.getUserName` — `org/h2/security/auth/AuthenticationInfo.java:36`
- `AuthenticationInfo.setNestedIdentity` — `org/h2/security/auth/AuthenticationInfo.java:76`

### `Authenticator` — `org/h2/security/auth/Authenticator.java:14`

- `Authenticator.authenticate` — `org/h2/security/auth/Authenticator.java:25`
- `Authenticator.init` — `org/h2/security/auth/Authenticator.java:33`

### `AuthenticatorFactory` — `org/h2/security/auth/AuthenticatorFactory.java:11`

- `AuthenticatorFactory.createAuthenticator` — `org/h2/security/auth/AuthenticatorFactory.java:17`

### `ConfigProperties` — `org/h2/security/auth/ConfigProperties.java:17`

- `ConfigProperties.getBooleanValue` — `org/h2/security/auth/ConfigProperties.java:107`
- `ConfigProperties.getIntValue` — `org/h2/security/auth/ConfigProperties.java:77`
- `ConfigProperties.getStringValue` — `org/h2/security/auth/ConfigProperties.java:47`

### `Configurable` — `org/h2/security/auth/Configurable.java:11`

- `Configurable.configure` — `org/h2/security/auth/Configurable.java:16`

### `DefaultAuthenticator` — `org/h2/security/auth/DefaultAuthenticator.java:53`

- `DefaultAuthenticator.addRealm` — `org/h2/security/auth/DefaultAuthenticator.java:160`
- `DefaultAuthenticator.authenticate` — `org/h2/security/auth/DefaultAuthenticator.java:340`
- `DefaultAuthenticator.configureFromUrl` — `org/h2/security/auth/DefaultAuthenticator.java:255`
- `DefaultAuthenticator.getUserToRolesMappers` — `org/h2/security/auth/DefaultAuthenticator.java:169`
- `DefaultAuthenticator.init` — `org/h2/security/auth/DefaultAuthenticator.java:194`
- `DefaultAuthenticator.isAllowUserRegistration` — `org/h2/security/auth/DefaultAuthenticator.java:116`
- `DefaultAuthenticator.isCreateMissingRoles` — `org/h2/security/auth/DefaultAuthenticator.java:137`
- `DefaultAuthenticator.isPersistUsers` — `org/h2/security/auth/DefaultAuthenticator.java:96`
- `DefaultAuthenticator.setAllowUserRegistration` — `org/h2/security/auth/DefaultAuthenticator.java:126`
- `DefaultAuthenticator.setCreateMissingRoles` — `org/h2/security/auth/DefaultAuthenticator.java:148`
- `DefaultAuthenticator.setPersistUsers` — `org/h2/security/auth/DefaultAuthenticator.java:106`
- `DefaultAuthenticator.setUserToRolesMappers` — `org/h2/security/auth/DefaultAuthenticator.java:173`

### `H2AuthConfig` — `org/h2/security/auth/H2AuthConfig.java:14`

- `H2AuthConfig.getRealms` — `org/h2/security/auth/H2AuthConfig.java:62`
- `H2AuthConfig.getUserToRolesMappers` — `org/h2/security/auth/H2AuthConfig.java:83`
- `H2AuthConfig.isAllowUserRegistration` — `org/h2/security/auth/H2AuthConfig.java:28`
- `H2AuthConfig.isCreateMissingRoles` — `org/h2/security/auth/H2AuthConfig.java:44`
- `H2AuthConfig.setAllowUserRegistration` — `org/h2/security/auth/H2AuthConfig.java:35`
- `H2AuthConfig.setCreateMissingRoles` — `org/h2/security/auth/H2AuthConfig.java:53`
- `H2AuthConfig.setRealms` — `org/h2/security/auth/H2AuthConfig.java:74`
- `H2AuthConfig.setUserToRolesMappers` — `org/h2/security/auth/H2AuthConfig.java:95`

### `H2AuthConfigXml` — `org/h2/security/auth/H2AuthConfigXml.java:26`

- `H2AuthConfigXml.endElement` — `org/h2/security/auth/H2AuthConfigXml.java:69`
- `H2AuthConfigXml.getResult` — `org/h2/security/auth/H2AuthConfigXml.java:102`
- `H2AuthConfigXml.parseFrom` — `org/h2/security/auth/H2AuthConfigXml.java:115`
- `H2AuthConfigXml.resolveEntity` — `org/h2/security/auth/H2AuthConfigXml.java:76`
- `H2AuthConfigXml.startElement` — `org/h2/security/auth/H2AuthConfigXml.java:32`

### `HasConfigProperties` — `org/h2/security/auth/HasConfigProperties.java:13`

- `HasConfigProperties.getProperties` — `org/h2/security/auth/HasConfigProperties.java:14`

### `PropertyConfig` — `org/h2/security/auth/PropertyConfig.java:11`

- `PropertyConfig.getName` — `org/h2/security/auth/PropertyConfig.java:25`
- `PropertyConfig.getValue` — `org/h2/security/auth/PropertyConfig.java:33`
- `PropertyConfig.setName` — `org/h2/security/auth/PropertyConfig.java:29`
- `PropertyConfig.setValue` — `org/h2/security/auth/PropertyConfig.java:37`

### `RealmConfig` — `org/h2/security/auth/RealmConfig.java:14`

- `RealmConfig.getName` — `org/h2/security/auth/RealmConfig.java:25`
- `RealmConfig.getProperties` — `org/h2/security/auth/RealmConfig.java:57`
- `RealmConfig.getValidatorClass` — `org/h2/security/auth/RealmConfig.java:43`
- `RealmConfig.setName` — `org/h2/security/auth/RealmConfig.java:34`
- `RealmConfig.setValidatorClass` — `org/h2/security/auth/RealmConfig.java:52`

### `UserToRolesMapperConfig` — `org/h2/security/auth/UserToRolesMapperConfig.java:16`

- `UserToRolesMapperConfig.getClassName` — `org/h2/security/auth/UserToRolesMapperConfig.java:24`
- `UserToRolesMapperConfig.getProperties` — `org/h2/security/auth/UserToRolesMapperConfig.java:39`
- `UserToRolesMapperConfig.setClassName` — `org/h2/security/auth/UserToRolesMapperConfig.java:31`

## org.h2.security.auth.impl

### `AssignRealmNameRole` — `org/h2/security/auth/impl/AssignRealmNameRole.java:26`

- `AssignRealmNameRole.configure` — `org/h2/security/auth/impl/AssignRealmNameRole.java:39`
- `AssignRealmNameRole.mapUserToRoles` — `org/h2/security/auth/impl/AssignRealmNameRole.java:44`

### `JaasCredentialsValidator` — `org/h2/security/auth/impl/JaasCredentialsValidator.java:32`

- `JaasCredentialsValidator.configure` — `org/h2/security/auth/impl/JaasCredentialsValidator.java:51`
- `JaasCredentialsValidator.handle` — `org/h2/security/auth/impl/JaasCredentialsValidator.java:64`
- `JaasCredentialsValidator.validateCredentials` — `org/h2/security/auth/impl/JaasCredentialsValidator.java:77`

### `LdapCredentialsValidator` — `org/h2/security/auth/impl/LdapCredentialsValidator.java:32`

- `LdapCredentialsValidator.buildBindDn` — `org/h2/security/auth/impl/LdapCredentialsValidator.java:92`
- `LdapCredentialsValidator.configure` — `org/h2/security/auth/impl/LdapCredentialsValidator.java:41`
- `LdapCredentialsValidator.validateCredentials` — `org/h2/security/auth/impl/LdapCredentialsValidator.java:50`

### `StaticRolesMapper` — `org/h2/security/auth/impl/StaticRolesMapper.java:27`

- `StaticRolesMapper.configure` — `org/h2/security/auth/impl/StaticRolesMapper.java:39`
- `StaticRolesMapper.mapUserToRoles` — `org/h2/security/auth/impl/StaticRolesMapper.java:47`

### `StaticUserCredentialsValidator` — `org/h2/security/auth/impl/StaticUserCredentialsValidator.java:25`

- `StaticUserCredentialsValidator.configure` — `org/h2/security/auth/impl/StaticUserCredentialsValidator.java:60`
- `StaticUserCredentialsValidator.validateCredentials` — `org/h2/security/auth/impl/StaticUserCredentialsValidator.java:44`

## org.h2.server

### `Service` — `org/h2/server/Service.java:16`

- `Service.getAllowOthers` — `org/h2/server/Service.java:64`
- `Service.getName` — `org/h2/server/Service.java:71`
- `Service.getPort` — `org/h2/server/Service.java:85`
- `Service.getType` — `org/h2/server/Service.java:78`
- `Service.getURL` — `org/h2/server/Service.java:31`
- `Service.init` — `org/h2/server/Service.java:24`
- `Service.isDaemon` — `org/h2/server/Service.java:92`
- `Service.isRunning` — `org/h2/server/Service.java:57`
- `Service.listen` — `org/h2/server/Service.java:44`
- `Service.start` — `org/h2/server/Service.java:38`
- `Service.stop` — `org/h2/server/Service.java:49`

### `ShutdownHandler` — `org/h2/server/ShutdownHandler.java:11`

- `ShutdownHandler.shutdown` — `org/h2/server/ShutdownHandler.java:16`

### `TcpServer` — `org/h2/server/TcpServer.java:41`

- `TcpServer.checkKeyAndGetDatabaseName` — `org/h2/server/TcpServer.java:512`
- `TcpServer.getAllowOthers` — `org/h2/server/TcpServer.java:420`
- `TcpServer.getManagementDbName` — `org/h2/server/TcpServer.java:83`
- `TcpServer.getName` — `org/h2/server/TcpServer.java:430`
- `TcpServer.getPort` — `org/h2/server/TcpServer.java:204`
- `TcpServer.getSSL` — `org/h2/server/TcpServer.java:214`
- `TcpServer.getType` — `org/h2/server/TcpServer.java:425`
- `TcpServer.getURL` — `org/h2/server/TcpServer.java:199`
- `TcpServer.init` — `org/h2/server/TcpServer.java:166`
- `TcpServer.isDaemon` — `org/h2/server/TcpServer.java:523`
- `TcpServer.isRunning` — `org/h2/server/TcpServer.java:285`
- `TcpServer.listen` — `org/h2/server/TcpServer.java:254`
- `TcpServer.setShutdownHandler` — `org/h2/server/TcpServer.java:118`
- `TcpServer.shutdown` — `org/h2/server/TcpServer.java:448`
- `TcpServer.start` — `org/h2/server/TcpServer.java:238`
- `TcpServer.stop` — `org/h2/server/TcpServer.java:302`
- `TcpServer.stopServer` — `org/h2/server/TcpServer.java:349`

### `TcpServerThread` — `org/h2/server/TcpServerThread.java:54`

- `TcpServerThread.getPos` — `org/h2/server/TcpServerThread.java:729`
- `TcpServerThread.read` — `org/h2/server/TcpServerThread.java:703`
- `TcpServerThread.run` — `org/h2/server/TcpServerThread.java:84`
- `TcpServerThread.skip` — `org/h2/server/TcpServerThread.java:721`

## org.h2.server.pg

### `PgServer` — `org/h2/server/pg/PgServer.java:37`

- `PgServer.checkKeyAndGetDatabaseName` — `org/h2/server/pg/PgServer.java:481`
- `PgServer.convertType` — `org/h2/server/pg/PgServer.java:396`
- `PgServer.formatType` — `org/h2/server/pg/PgServer.java:315`
- `PgServer.getAllowOthers` — `org/h2/server/pg/PgServer.java:291`
- `PgServer.getName` — `org/h2/server/pg/PgServer.java:301`
- `PgServer.getPort` — `org/h2/server/pg/PgServer.java:159`
- `PgServer.getType` — `org/h2/server/pg/PgServer.java:296`
- `PgServer.getURL` — `org/h2/server/pg/PgServer.java:154`
- `PgServer.init` — `org/h2/server/pg/PgServer.java:88`
- `PgServer.isDaemon` — `org/h2/server/pg/PgServer.java:492`
- `PgServer.isRunning` — `org/h2/server/pg/PgServer.java:255`
- `PgServer.listen` — `org/h2/server/pg/PgServer.java:191`
- `PgServer.start` — `org/h2/server/pg/PgServer.java:176`
- `PgServer.stop` — `org/h2/server/pg/PgServer.java:225`

### `PgServerThread` — `org/h2/server/pg/PgServerThread.java:76`

- `PgServerThread.run` — `org/h2/server/pg/PgServerThread.java:164`

## org.h2.server.web

### `ConnectionInfo` — `org/h2/server/web/ConnectionInfo.java:15`

- `ConnectionInfo.compareTo` — `org/h2/server/web/ConnectionInfo.java:62`

### `DbStarter` — `org/h2/server/web/DbStarter.java:24`

- `DbStarter.contextDestroyed` — `org/h2/server/web/DbStarter.java:74`
- `DbStarter.contextInitialized` — `org/h2/server/web/DbStarter.java:30`
- `DbStarter.getConnection` — `org/h2/server/web/DbStarter.java:69`

### `JakartaDbStarter` — `org/h2/server/web/JakartaDbStarter.java:24`

- `JakartaDbStarter.contextDestroyed` — `org/h2/server/web/JakartaDbStarter.java:74`
- `JakartaDbStarter.contextInitialized` — `org/h2/server/web/JakartaDbStarter.java:30`
- `JakartaDbStarter.getConnection` — `org/h2/server/web/JakartaDbStarter.java:69`

### `JakartaWebServlet` — `org/h2/server/web/JakartaWebServlet.java:29`

- `JakartaWebServlet.destroy` — `org/h2/server/web/JakartaWebServlet.java:57`
- `JakartaWebServlet.doGet` — `org/h2/server/web/JakartaWebServlet.java:98`
- `JakartaWebServlet.doPost` — `org/h2/server/web/JakartaWebServlet.java:176`
- `JakartaWebServlet.init` — `org/h2/server/web/JakartaWebServlet.java:35`

### `PageParser` — `org/h2/server/web/PageParser.java:20`

- `PageParser.escapeHtml` — `org/h2/server/web/PageParser.java:235`
- `PageParser.parse` — `org/h2/server/web/PageParser.java:44`

### `WebApp` — `org/h2/server/web/WebApp.java:73`

- `WebApp.hasNext` — `org/h2/server/web/WebApp.java:1110`
- `WebApp.next` — `org/h2/server/web/WebApp.java:1114`

### `WebServer` — `org/h2/server/web/WebServer.java:53`

- `WebServer.addSession` — `org/h2/server/web/WebServer.java:859`
- `WebServer.encodeAdminPassword` — `org/h2/server/web/WebServer.java:973`
- `WebServer.getAllowOthers` — `org/h2/server/web/WebServer.java:570`
- `WebServer.getCommandHistoryList` — `org/h2/server/web/WebServer.java:637`
- `WebServer.getFileName` — `org/h2/server/web/WebServer.java:882`
- `WebServer.getHost` — `org/h2/server/web/WebServer.java:389`
- `WebServer.getName` — `org/h2/server/web/WebServer.java:558`
- `WebServer.getPort` — `org/h2/server/web/WebServer.java:619`
- `WebServer.getType` — `org/h2/server/web/WebServer.java:553`
- `WebServer.getURL` — `org/h2/server/web/WebServer.java:381`
- `WebServer.init` — `org/h2/server/web/WebServer.java:311`
- `WebServer.isCommandHistoryAllowed` — `org/h2/server/web/WebServer.java:623`
- `WebServer.isDaemon` — `org/h2/server/web/WebServer.java:935`
- `WebServer.isRunning` — `org/h2/server/web/WebServer.java:433`
- `WebServer.isStopped` — `org/h2/server/web/WebServer.java:449`
- `WebServer.listen` — `org/h2/server/web/WebServer.java:418`
- `WebServer.run` — `org/h2/server/web/WebServer.java:896`
- `WebServer.saveCommandHistoryList` — `org/h2/server/web/WebServer.java:671`
- `WebServer.setAllowSecureCreation` — `org/h2/server/web/WebServer.java:304`
- `WebServer.setCommandHistoryAllowed` — `org/h2/server/web/WebServer.java:627`
- `WebServer.setKey` — `org/h2/server/web/WebServer.java:294`
- `WebServer.setShutdownHandler` — `org/h2/server/web/WebServer.java:848`
- `WebServer.start` — `org/h2/server/web/WebServer.java:411`
- `WebServer.stop` — `org/h2/server/web/WebServer.java:454`

### `WebServlet` — `org/h2/server/web/WebServlet.java:29`

- `WebServlet.destroy` — `org/h2/server/web/WebServlet.java:57`
- `WebServlet.doGet` — `org/h2/server/web/WebServlet.java:98`
- `WebServlet.doPost` — `org/h2/server/web/WebServlet.java:176`
- `WebServlet.init` — `org/h2/server/web/WebServlet.java:35`

## org.h2.store

### `CountingReaderInputStream` — `org/h2/store/CountingReaderInputStream.java:23`

- `CountingReaderInputStream.close` — `org/h2/store/CountingReaderInputStream.java:108`
- `CountingReaderInputStream.getLength` — `org/h2/store/CountingReaderInputStream.java:103`
- `CountingReaderInputStream.read` — `org/h2/store/CountingReaderInputStream.java:44`

### `Data` — `org/h2/store/Data.java:28`

- `Data.checkCapacity` — `org/h2/store/Data.java:171`
- `Data.copyString` — `org/h2/store/Data.java:204`
- `Data.create` — `org/h2/store/Data.java:92`
- `Data.fillAligned` — `org/h2/store/Data.java:188`
- `Data.getBytes` — `org/h2/store/Data.java:111`
- `Data.length` — `org/h2/store/Data.java:102`
- `Data.read` — `org/h2/store/Data.java:142`
- `Data.readByte` — `org/h2/store/Data.java:161`
- `Data.readInt` — `org/h2/store/Data.java:61`
- `Data.reset` — `org/h2/store/Data.java:118`
- `Data.setPos` — `org/h2/store/Data.java:152`
- `Data.write` — `org/h2/store/Data.java:129`
- `Data.writeInt` — `org/h2/store/Data.java:50`

### `DataHandler` — `org/h2/store/DataHandler.java:17`

- `DataHandler.checkPowerOff` — `org/h2/store/DataHandler.java:42`
- `DataHandler.checkWritingAllowed` — `org/h2/store/DataHandler.java:49`
- `DataHandler.getCompareMode` — `org/h2/store/DataHandler.java:104`
- `DataHandler.getDatabasePath` — `org/h2/store/DataHandler.java:24`
- `DataHandler.getLobFileListCache` — `org/h2/store/DataHandler.java:77`
- `DataHandler.getLobStorage` — `org/h2/store/DataHandler.java:84`
- `DataHandler.getLobSyncObject` — `org/h2/store/DataHandler.java:70`
- `DataHandler.getMaxLengthInplaceLob` — `org/h2/store/DataHandler.java:56`
- `DataHandler.getTempFileDeleter` — `org/h2/store/DataHandler.java:63`
- `DataHandler.openFile` — `org/h2/store/DataHandler.java:34`
- `DataHandler.readLob` — `org/h2/store/DataHandler.java:97`

### `DataReader` — `org/h2/store/DataReader.java:17`

- `DataReader.close` — `org/h2/store/DataReader.java:93`
- `DataReader.fillInStackTrace` — `org/h2/store/DataReader.java:126`
- `DataReader.read` — `org/h2/store/DataReader.java:98`
- `DataReader.readByte` — `org/h2/store/DataReader.java:36`
- `DataReader.readVarInt` — `org/h2/store/DataReader.java:50`

### `FileLister` — `org/h2/store/FileLister.java:23`

- `FileLister.getDatabaseFiles` — `org/h2/store/FileLister.java:95`
- `FileLister.getDir` — `org/h2/store/FileLister.java:78`
- `FileLister.tryUnlockDatabase` — `org/h2/store/FileLister.java:37`

### `FileLock` — `org/h2/store/FileLock.java:39`

- `FileLock.getFileLockMethod` — `org/h2/store/FileLock.java:458`
- `FileLock.getUniqueId` — `org/h2/store/FileLock.java:472`
- `FileLock.load` — `org/h2/store/FileLock.java:262`
- `FileLock.lock` — `org/h2/store/FileLock.java:103`
- `FileLock.run` — `org/h2/store/FileLock.java:477`
- `FileLock.save` — `org/h2/store/FileLock.java:184`
- `FileLock.setProperty` — `org/h2/store/FileLock.java:171`
- `FileLock.unlock` — `org/h2/store/FileLock.java:126`

### `FileLockMethod` — `org/h2/store/FileLockMethod.java:7`


### `FileStore` — `org/h2/store/FileStore.java:26`

- `FileStore.autoDelete` — `org/h2/store/FileStore.java:429`
- `FileStore.close` — `org/h2/store/FileStore.java:221`
- `FileStore.closeAndDeleteSilently` — `org/h2/store/FileStore.java:249`
- `FileStore.closeFile` — `org/h2/store/FileStore.java:447`
- `FileStore.closeSilently` — `org/h2/store/FileStore.java:238`
- `FileStore.getFilePointer` — `org/h2/store/FileStore.java:400`
- `FileStore.init` — `org/h2/store/FileStore.java:185`
- `FileStore.length` — `org/h2/store/FileStore.java:373`
- `FileStore.open` — `org/h2/store/FileStore.java:103`
- `FileStore.openFile` — `org/h2/store/FileStore.java:470`
- `FileStore.readFully` — `org/h2/store/FileStore.java:275`
- `FileStore.readFullyDirect` — `org/h2/store/FileStore.java:264`
- `FileStore.releaseLock` — `org/h2/store/FileStore.java:501`
- `FileStore.seek` — `org/h2/store/FileStore.java:293`
- `FileStore.setCheckedWriting` — `org/h2/store/FileStore.java:165`
- `FileStore.setLength` — `org/h2/store/FileStore.java:346`
- `FileStore.stopAutoDelete` — `org/h2/store/FileStore.java:438`
- `FileStore.sync` — `org/h2/store/FileStore.java:417`
- `FileStore.tryLock` — `org/h2/store/FileStore.java:488`
- `FileStore.write` — `org/h2/store/FileStore.java:325`

### `FileStoreInputStream` — `org/h2/store/FileStoreInputStream.java:18`

- `FileStoreInputStream.available` — `org/h2/store/FileStoreInputStream.java:48`
- `FileStoreInputStream.close` — `org/h2/store/FileStoreInputStream.java:132`
- `FileStoreInputStream.read` — `org/h2/store/FileStoreInputStream.java:53`

### `FileStoreOutputStream` — `org/h2/store/FileStoreOutputStream.java:17`

- `FileStoreOutputStream.close` — `org/h2/store/FileStoreOutputStream.java:74`
- `FileStoreOutputStream.write` — `org/h2/store/FileStoreOutputStream.java:37`

### `InDoubtTransaction` — `org/h2/store/InDoubtTransaction.java:13`

- `InDoubtTransaction.getState` — `org/h2/store/InDoubtTransaction.java:44`
- `InDoubtTransaction.getStateDescription` — `org/h2/store/InDoubtTransaction.java:51`
- `InDoubtTransaction.getTransactionName` — `org/h2/store/InDoubtTransaction.java:70`
- `InDoubtTransaction.setState` — `org/h2/store/InDoubtTransaction.java:37`

### `LobStorageFrontend` — `org/h2/store/LobStorageFrontend.java:20`

- `LobStorageFrontend.copyLob` — `org/h2/store/LobStorageFrontend.java:68`
- `LobStorageFrontend.createBlob` — `org/h2/store/LobStorageFrontend.java:78`
- `LobStorageFrontend.createClob` — `org/h2/store/LobStorageFrontend.java:93`
- `LobStorageFrontend.getInputStream` — `org/h2/store/LobStorageFrontend.java:49`
- `LobStorageFrontend.isReadOnly` — `org/h2/store/LobStorageFrontend.java:63`
- `LobStorageFrontend.removeAllForTable` — `org/h2/store/LobStorageFrontend.java:73`
- `LobStorageFrontend.removeLob` — `org/h2/store/LobStorageFrontend.java:44`

### `LobStorageInterface` — `org/h2/store/LobStorageInterface.java:19`

- `LobStorageInterface.close` — `org/h2/store/LobStorageInterface.java:93`
- `LobStorageInterface.copyLob` — `org/h2/store/LobStorageInterface.java:46`
- `LobStorageInterface.createBlob` — `org/h2/store/LobStorageInterface.java:37`
- `LobStorageInterface.createClob` — `org/h2/store/LobStorageInterface.java:28`
- `LobStorageInterface.getInputStream` — `org/h2/store/LobStorageInterface.java:56`
- `LobStorageInterface.isReadOnly` — `org/h2/store/LobStorageInterface.java:88`
- `LobStorageInterface.removeAllForTable` — `org/h2/store/LobStorageInterface.java:81`
- `LobStorageInterface.removeLob` — `org/h2/store/LobStorageInterface.java:74`

### `LobStorageRemoteInputStream` — `org/h2/store/LobStorageRemoteInputStream.java:18`

- `LobStorageRemoteInputStream.read` — `org/h2/store/LobStorageRemoteInputStream.java:41`

### `RangeInputStream` — `org/h2/store/RangeInputStream.java:17`

- `RangeInputStream.available` — `org/h2/store/RangeInputStream.java:76`
- `RangeInputStream.close` — `org/h2/store/RangeInputStream.java:85`
- `RangeInputStream.mark` — `org/h2/store/RangeInputStream.java:90`
- `RangeInputStream.markSupported` — `org/h2/store/RangeInputStream.java:99`
- `RangeInputStream.read` — `org/h2/store/RangeInputStream.java:39`
- `RangeInputStream.reset` — `org/h2/store/RangeInputStream.java:94`
- `RangeInputStream.skip` — `org/h2/store/RangeInputStream.java:66`

### `RangeReader` — `org/h2/store/RangeReader.java:16`

- `RangeReader.close` — `org/h2/store/RangeReader.java:100`
- `RangeReader.mark` — `org/h2/store/RangeReader.java:90`
- `RangeReader.markSupported` — `org/h2/store/RangeReader.java:85`
- `RangeReader.read` — `org/h2/store/RangeReader.java:40`
- `RangeReader.ready` — `org/h2/store/RangeReader.java:77`
- `RangeReader.reset` — `org/h2/store/RangeReader.java:95`
- `RangeReader.skip` — `org/h2/store/RangeReader.java:67`

### `RecoverTester` — `org/h2/store/RecoverTester.java:32`

- `RecoverTester.init` — `org/h2/store/RecoverTester.java:50`
- `RecoverTester.log` — `org/h2/store/RecoverTester.java:58`
- `RecoverTester.setTestEvery` — `org/h2/store/RecoverTester.java:172`

## org.h2.store.fs

### `FakeFileChannel` — `org/h2/store/fs/FakeFileChannel.java:19`

- `FakeFileChannel.force` — `org/h2/store/fs/FakeFileChannel.java:109`
- `FakeFileChannel.lock` — `org/h2/store/fs/FakeFileChannel.java:34`
- `FakeFileChannel.map` — `org/h2/store/fs/FakeFileChannel.java:39`
- `FakeFileChannel.position` — `org/h2/store/fs/FakeFileChannel.java:44`
- `FakeFileChannel.read` — `org/h2/store/fs/FakeFileChannel.java:54`
- `FakeFileChannel.size` — `org/h2/store/fs/FakeFileChannel.java:69`
- `FakeFileChannel.transferFrom` — `org/h2/store/fs/FakeFileChannel.java:74`
- `FakeFileChannel.transferTo` — `org/h2/store/fs/FakeFileChannel.java:79`
- `FakeFileChannel.truncate` — `org/h2/store/fs/FakeFileChannel.java:84`
- `FakeFileChannel.tryLock` — `org/h2/store/fs/FakeFileChannel.java:89`
- `FakeFileChannel.write` — `org/h2/store/fs/FakeFileChannel.java:94`

### `FileBase` — `org/h2/store/fs/FileBase.java:19`

- `FileBase.force` — `org/h2/store/fs/FileBase.java:42`
- `FileBase.lock` — `org/h2/store/fs/FileBase.java:52`
- `FileBase.map` — `org/h2/store/fs/FileBase.java:58`
- `FileBase.read` — `org/h2/store/fs/FileBase.java:22`
- `FileBase.transferFrom` — `org/h2/store/fs/FileBase.java:70`
- `FileBase.transferTo` — `org/h2/store/fs/FileBase.java:75`
- `FileBase.tryLock` — `org/h2/store/fs/FileBase.java:80`
- `FileBase.write` — `org/h2/store/fs/FileBase.java:32`

### `FileBaseDefault` — `org/h2/store/fs/FileBaseDefault.java:16`

- `FileBaseDefault.position` — `org/h2/store/fs/FileBaseDefault.java:21`
- `FileBaseDefault.read` — `org/h2/store/fs/FileBaseDefault.java:35`
- `FileBaseDefault.truncate` — `org/h2/store/fs/FileBaseDefault.java:53`
- `FileBaseDefault.write` — `org/h2/store/fs/FileBaseDefault.java:44`

### `FilePath` — `org/h2/store/fs/FilePath.java:24`

- `FilePath.canWrite` — `org/h2/store/fs/FilePath.java:201`
- `FilePath.createDirectory` — `org/h2/store/fs/FilePath.java:206`
- `FilePath.createFile` — `org/h2/store/fs/FilePath.java:132`
- `FilePath.createTempFile` — `org/h2/store/fs/FilePath.java:284`
- `FilePath.delete` — `org/h2/store/fs/FilePath.java:145`
- `FilePath.exists` — `org/h2/store/fs/FilePath.java:139`
- `FilePath.get` — `org/h2/store/fs/FilePath.java:76`
- `FilePath.getName` — `org/h2/store/fs/FilePath.java:213`
- `FilePath.getParent` — `org/h2/store/fs/FilePath.java:166`
- `FilePath.getPath` — `org/h2/store/fs/FilePath.java:340`
- `FilePath.getScheme` — `org/h2/store/fs/FilePath.java:329`
- `FilePath.isAbsolute` — `org/h2/store/fs/FilePath.java:187`
- `FilePath.isDirectory` — `org/h2/store/fs/FilePath.java:173`
- `FilePath.isRegularFile` — `org/h2/store/fs/FilePath.java:180`
- `FilePath.lastModified` — `org/h2/store/fs/FilePath.java:194`
- `FilePath.moveTo` — `org/h2/store/fs/FilePath.java:125`
- `FilePath.newDirectoryStream` — `org/h2/store/fs/FilePath.java:152`
- `FilePath.newFileChannelOutputStream` — `org/h2/store/fs/FilePath.java:238`
- `FilePath.newInputStream` — `org/h2/store/fs/FilePath.java:264`
- `FilePath.newOutputStream` — `org/h2/store/fs/FilePath.java:226`
- `FilePath.open` — `org/h2/store/fs/FilePath.java:256`
- `FilePath.register` — `org/h2/store/fs/FilePath.java:98`
- `FilePath.setReadOnly` — `org/h2/store/fs/FilePath.java:273`
- `FilePath.size` — `org/h2/store/fs/FilePath.java:116`

### `FilePathWrapper` — `org/h2/store/fs/FilePathWrapper.java:18`

- `FilePathWrapper.canWrite` — `org/h2/store/fs/FilePathWrapper.java:72`
- `FilePathWrapper.createDirectory` — `org/h2/store/fs/FilePathWrapper.java:77`
- `FilePathWrapper.createFile` — `org/h2/store/fs/FilePathWrapper.java:82`
- `FilePathWrapper.createTempFile` — `org/h2/store/fs/FilePathWrapper.java:166`
- `FilePathWrapper.delete` — `org/h2/store/fs/FilePathWrapper.java:87`
- `FilePathWrapper.exists` — `org/h2/store/fs/FilePathWrapper.java:92`
- `FilePathWrapper.getParent` — `org/h2/store/fs/FilePathWrapper.java:97`
- `FilePathWrapper.getPath` — `org/h2/store/fs/FilePathWrapper.java:23`
- `FilePathWrapper.isAbsolute` — `org/h2/store/fs/FilePathWrapper.java:102`
- `FilePathWrapper.isDirectory` — `org/h2/store/fs/FilePathWrapper.java:107`
- `FilePathWrapper.isRegularFile` — `org/h2/store/fs/FilePathWrapper.java:112`
- `FilePathWrapper.lastModified` — `org/h2/store/fs/FilePathWrapper.java:117`
- `FilePathWrapper.moveTo` — `org/h2/store/fs/FilePathWrapper.java:136`
- `FilePathWrapper.newDirectoryStream` — `org/h2/store/fs/FilePathWrapper.java:127`
- `FilePathWrapper.newInputStream` — `org/h2/store/fs/FilePathWrapper.java:141`
- `FilePathWrapper.newOutputStream` — `org/h2/store/fs/FilePathWrapper.java:146`
- `FilePathWrapper.open` — `org/h2/store/fs/FilePathWrapper.java:151`
- `FilePathWrapper.setReadOnly` — `org/h2/store/fs/FilePathWrapper.java:156`
- `FilePathWrapper.size` — `org/h2/store/fs/FilePathWrapper.java:161`
- `FilePathWrapper.toRealPath` — `org/h2/store/fs/FilePathWrapper.java:122`
- `FilePathWrapper.unwrap` — `org/h2/store/fs/FilePathWrapper.java:38`
- `FilePathWrapper.wrap` — `org/h2/store/fs/FilePathWrapper.java:33`

### `FileUtils` — `org/h2/store/fs/FileUtils.java:33`

- `FileUtils.canWrite` — `org/h2/store/fs/FileUtils.java:317`
- `FileUtils.createDirectories` — `org/h2/store/fs/FileUtils.java:372`
- `FileUtils.createDirectory` — `org/h2/store/fs/FileUtils.java:84`
- `FileUtils.createFile` — `org/h2/store/fs/FileUtils.java:96`
- `FileUtils.createTempFile` — `org/h2/store/fs/FileUtils.java:412`
- `FileUtils.delete` — `org/h2/store/fs/FileUtils.java:108`
- `FileUtils.deleteRecursive` — `org/h2/store/fs/FileUtils.java:352`
- `FileUtils.exists` — `org/h2/store/fs/FileUtils.java:73`
- `FileUtils.getName` — `org/h2/store/fs/FileUtils.java:182`
- `FileUtils.getParent` — `org/h2/store/fs/FileUtils.java:131`
- `FileUtils.isAbsolute` — `org/h2/store/fs/FileUtils.java:143`
- `FileUtils.isDirectory` — `org/h2/store/fs/FileUtils.java:238`
- `FileUtils.isRegularFile` — `org/h2/store/fs/FileUtils.java:248`
- `FileUtils.lastModified` — `org/h2/store/fs/FileUtils.java:213`
- `FileUtils.modeToOptions` — `org/h2/store/fs/FileUtils.java:455`
- `FileUtils.move` — `org/h2/store/fs/FileUtils.java:159`
- `FileUtils.moveAtomicReplace` — `org/h2/store/fs/FileUtils.java:171`
- `FileUtils.newBufferedReader` — `org/h2/store/fs/FileUtils.java:290`
- `FileUtils.newDirectoryStream` — `org/h2/store/fs/FileUtils.java:194`
- `FileUtils.newInputStream` — `org/h2/store/fs/FileUtils.java:276`
- `FileUtils.newOutputStream` — `org/h2/store/fs/FileUtils.java:305`
- `FileUtils.open` — `org/h2/store/fs/FileUtils.java:262`
- `FileUtils.readFully` — `org/h2/store/fs/FileUtils.java:425`
- `FileUtils.setReadOnly` — `org/h2/store/fs/FileUtils.java:329`

### `Recorder` — `org/h2/store/fs/Recorder.java:11`

- `Recorder.log` — `org/h2/store/fs/Recorder.java:57`

## org.h2.store.fs.async

### `FilePathAsync` — `org/h2/store/fs/async/FilePathAsync.java:16`

- `FilePathAsync.getScheme` — `org/h2/store/fs/async/FilePathAsync.java:24`
- `FilePathAsync.open` — `org/h2/store/fs/async/FilePathAsync.java:19`

## org.h2.store.fs.disk

### `FilePathDisk` — `org/h2/store/fs/disk/FilePathDisk.java:53`

- `FilePathDisk.canWrite` — `org/h2/store/fs/disk/FilePathDisk.java:259`
- `FilePathDisk.createDirectory` — `org/h2/store/fs/disk/FilePathDisk.java:369`
- `FilePathDisk.createFile` — `org/h2/store/fs/disk/FilePathDisk.java:194`
- `FilePathDisk.createTempFile` — `org/h2/store/fs/disk/FilePathDisk.java:479`
- `FilePathDisk.delete` — `org/h2/store/fs/disk/FilePathDisk.java:216`
- `FilePathDisk.exists` — `org/h2/store/fs/disk/FilePathDisk.java:211`
- `FilePathDisk.expandUserHomeDirectory` — `org/h2/store/fs/disk/FilePathDisk.java:129`
- `FilePathDisk.getParent` — `org/h2/store/fs/disk/FilePathDisk.java:339`
- `FilePathDisk.getPath` — `org/h2/store/fs/disk/FilePathDisk.java:58`
- `FilePathDisk.getScheme` — `org/h2/store/fs/disk/FilePathDisk.java:474`
- `FilePathDisk.isAbsolute` — `org/h2/store/fs/disk/FilePathDisk.java:355`
- `FilePathDisk.isDirectory` — `org/h2/store/fs/disk/FilePathDisk.java:345`
- `FilePathDisk.isRegularFile` — `org/h2/store/fs/disk/FilePathDisk.java:350`
- `FilePathDisk.lastModified` — `org/h2/store/fs/disk/FilePathDisk.java:360`
- `FilePathDisk.moveTo` — `org/h2/store/fs/disk/FilePathDisk.java:139`
- `FilePathDisk.newDirectoryStream` — `org/h2/store/fs/disk/FilePathDisk.java:248`
- `FilePathDisk.newInputStream` — `org/h2/store/fs/disk/FilePathDisk.java:416`
- `FilePathDisk.newOutputStream` — `org/h2/store/fs/disk/FilePathDisk.java:396`
- `FilePathDisk.open` — `org/h2/store/fs/disk/FilePathDisk.java:467`
- `FilePathDisk.setReadOnly` — `org/h2/store/fs/disk/FilePathDisk.java:269`
- `FilePathDisk.size` — `org/h2/store/fs/disk/FilePathDisk.java:66`
- `FilePathDisk.toRealPath` — `org/h2/store/fs/disk/FilePathDisk.java:304`

## org.h2.store.fs.encrypt

### `FileEncrypt` — `org/h2/store/fs/encrypt/FileEncrypt.java:24`

- `FileEncrypt.force` — `org/h2/store/fs/encrypt/FileEncrypt.java:280`
- `FileEncrypt.read` — `org/h2/store/fs/encrypt/FileEncrypt.java:152`
- `FileEncrypt.size` — `org/h2/store/fs/encrypt/FileEncrypt.java:256`
- `FileEncrypt.toString` — `org/h2/store/fs/encrypt/FileEncrypt.java:290`
- `FileEncrypt.tryLock` — `org/h2/store/fs/encrypt/FileEncrypt.java:285`
- `FileEncrypt.write` — `org/h2/store/fs/encrypt/FileEncrypt.java:202`

### `FilePathEncrypt` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:21`

- `FilePathEncrypt.getPasswordBytes` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:106`
- `FilePathEncrypt.getScheme` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:41`
- `FilePathEncrypt.newInputStream` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:72`
- `FilePathEncrypt.newOutputStream` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:67`
- `FilePathEncrypt.open` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:33`
- `FilePathEncrypt.register` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:28`
- `FilePathEncrypt.size` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:57`
- `FilePathEncrypt.unwrap` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:52`

## org.h2.store.fs.mem

### `FilePathMem` — `org/h2/store/fs/mem/FilePathMem.java:20`

- `FilePathMem.canWrite` — `org/h2/store/fs/mem/FilePathMem.java:109`
- `FilePathMem.createDirectory` — `org/h2/store/fs/mem/FilePathMem.java:158`
- `FilePathMem.createFile` — `org/h2/store/fs/mem/FilePathMem.java:53`
- `FilePathMem.delete` — `org/h2/store/fs/mem/FilePathMem.java:74`
- `FilePathMem.exists` — `org/h2/store/fs/mem/FilePathMem.java:64`
- `FilePathMem.getParent` — `org/h2/store/fs/mem/FilePathMem.java:114`
- `FilePathMem.getPath` — `org/h2/store/fs/mem/FilePathMem.java:27`
- `FilePathMem.getScheme` — `org/h2/store/fs/mem/FilePathMem.java:209`
- `FilePathMem.isAbsolute` — `org/h2/store/fs/mem/FilePathMem.java:142`
- `FilePathMem.isDirectory` — `org/h2/store/fs/mem/FilePathMem.java:120`
- `FilePathMem.isRegularFile` — `org/h2/store/fs/mem/FilePathMem.java:131`
- `FilePathMem.lastModified` — `org/h2/store/fs/mem/FilePathMem.java:153`
- `FilePathMem.moveTo` — `org/h2/store/fs/mem/FilePathMem.java:39`
- `FilePathMem.newDirectoryStream` — `org/h2/store/fs/mem/FilePathMem.java:87`
- `FilePathMem.open` — `org/h2/store/fs/mem/FilePathMem.java:169`
- `FilePathMem.setReadOnly` — `org/h2/store/fs/mem/FilePathMem.java:104`
- `FilePathMem.size` — `org/h2/store/fs/mem/FilePathMem.java:34`
- `FilePathMem.toRealPath` — `org/h2/store/fs/mem/FilePathMem.java:148`

### `FilePathMemLZF` — `org/h2/store/fs/mem/FilePathMemLZF.java:11`

- `FilePathMemLZF.getPath` — `org/h2/store/fs/mem/FilePathMemLZF.java:14`
- `FilePathMemLZF.getScheme` — `org/h2/store/fs/mem/FilePathMemLZF.java:26`

## org.h2.store.fs.niomapped

### `FilePathNioMapped` — `org/h2/store/fs/niomapped/FilePathNioMapped.java:16`

- `FilePathNioMapped.getScheme` — `org/h2/store/fs/niomapped/FilePathNioMapped.java:24`
- `FilePathNioMapped.open` — `org/h2/store/fs/niomapped/FilePathNioMapped.java:19`

## org.h2.store.fs.niomem

### `FilePathNioMem` — `org/h2/store/fs/niomem/FilePathNioMem.java:20`

- `FilePathNioMem.canWrite` — `org/h2/store/fs/niomem/FilePathNioMem.java:108`
- `FilePathNioMem.createDirectory` — `org/h2/store/fs/niomem/FilePathNioMem.java:159`
- `FilePathNioMem.createFile` — `org/h2/store/fs/niomem/FilePathNioMem.java:57`
- `FilePathNioMem.delete` — `org/h2/store/fs/niomem/FilePathNioMem.java:78`
- `FilePathNioMem.exists` — `org/h2/store/fs/niomem/FilePathNioMem.java:68`
- `FilePathNioMem.getParent` — `org/h2/store/fs/niomem/FilePathNioMem.java:113`
- `FilePathNioMem.getPath` — `org/h2/store/fs/niomem/FilePathNioMem.java:31`
- `FilePathNioMem.getScheme` — `org/h2/store/fs/niomem/FilePathNioMem.java:205`
- `FilePathNioMem.isAbsolute` — `org/h2/store/fs/niomem/FilePathNioMem.java:143`
- `FilePathNioMem.isDirectory` — `org/h2/store/fs/niomem/FilePathNioMem.java:119`
- `FilePathNioMem.isRegularFile` — `org/h2/store/fs/niomem/FilePathNioMem.java:131`
- `FilePathNioMem.lastModified` — `org/h2/store/fs/niomem/FilePathNioMem.java:154`
- `FilePathNioMem.moveTo` — `org/h2/store/fs/niomem/FilePathNioMem.java:43`
- `FilePathNioMem.newDirectoryStream` — `org/h2/store/fs/niomem/FilePathNioMem.java:88`
- `FilePathNioMem.open` — `org/h2/store/fs/niomem/FilePathNioMem.java:168`
- `FilePathNioMem.setReadOnly` — `org/h2/store/fs/niomem/FilePathNioMem.java:103`
- `FilePathNioMem.size` — `org/h2/store/fs/niomem/FilePathNioMem.java:38`
- `FilePathNioMem.toRealPath` — `org/h2/store/fs/niomem/FilePathNioMem.java:149`

### `FilePathNioMemLZF` — `org/h2/store/fs/niomem/FilePathNioMemLZF.java:11`

- `FilePathNioMemLZF.getPath` — `org/h2/store/fs/niomem/FilePathNioMemLZF.java:19`
- `FilePathNioMemLZF.getScheme` — `org/h2/store/fs/niomem/FilePathNioMemLZF.java:40`

## org.h2.store.fs.rec

### `FilePathRec` — `org/h2/store/fs/rec/FilePathRec.java:18`

- `FilePathRec.createFile` — `org/h2/store/fs/rec/FilePathRec.java:43`
- `FilePathRec.createTempFile` — `org/h2/store/fs/rec/FilePathRec.java:49`
- `FilePathRec.delete` — `org/h2/store/fs/rec/FilePathRec.java:55`
- `FilePathRec.getScheme` — `org/h2/store/fs/rec/FilePathRec.java:115`
- `FilePathRec.isTrace` — `org/h2/store/fs/rec/FilePathRec.java:77`
- `FilePathRec.moveTo` — `org/h2/store/fs/rec/FilePathRec.java:72`
- `FilePathRec.newOutputStream` — `org/h2/store/fs/rec/FilePathRec.java:66`
- `FilePathRec.open` — `org/h2/store/fs/rec/FilePathRec.java:61`
- `FilePathRec.register` — `org/h2/store/fs/rec/FilePathRec.java:29`
- `FilePathRec.setRecorder` — `org/h2/store/fs/rec/FilePathRec.java:38`
- `FilePathRec.setTrace` — `org/h2/store/fs/rec/FilePathRec.java:81`

## org.h2.store.fs.retry

### `FilePathRetryOnInterrupt` — `org/h2/store/fs/retry/FilePathRetryOnInterrupt.java:17`

- `FilePathRetryOnInterrupt.getScheme` — `org/h2/store/fs/retry/FilePathRetryOnInterrupt.java:30`
- `FilePathRetryOnInterrupt.open` — `org/h2/store/fs/retry/FilePathRetryOnInterrupt.java:25`

## org.h2.store.fs.split

### `FilePathSplit` — `org/h2/store/fs/split/FilePathSplit.java:25`

- `FilePathSplit.delete` — `org/h2/store/fs/split/FilePathSplit.java:54`
- `FilePathSplit.getScheme` — `org/h2/store/fs/split/FilePathSplit.java:238`
- `FilePathSplit.lastModified` — `org/h2/store/fs/split/FilePathSplit.java:66`
- `FilePathSplit.moveTo` — `org/h2/store/fs/split/FilePathSplit.java:183`
- `FilePathSplit.newDirectoryStream` — `org/h2/store/fs/split/FilePathSplit.java:95`
- `FilePathSplit.newInputStream` — `org/h2/store/fs/split/FilePathSplit.java:107`
- `FilePathSplit.newOutputStream` — `org/h2/store/fs/split/FilePathSplit.java:178`
- `FilePathSplit.open` — `org/h2/store/fs/split/FilePathSplit.java:122`
- `FilePathSplit.setReadOnly` — `org/h2/store/fs/split/FilePathSplit.java:40`
- `FilePathSplit.size` — `org/h2/store/fs/split/FilePathSplit.java:81`
- `FilePathSplit.unwrap` — `org/h2/store/fs/split/FilePathSplit.java:35`

## org.h2.store.fs.zip

### `FilePathZip` — `org/h2/store/fs/zip/FilePathZip.java:24`

- `FilePathZip.canWrite` — `org/h2/store/fs/zip/FilePathZip.java:124`
- `FilePathZip.createDirectory` — `org/h2/store/fs/zip/FilePathZip.java:34`
- `FilePathZip.createFile` — `org/h2/store/fs/zip/FilePathZip.java:39`
- `FilePathZip.createTempFile` — `org/h2/store/fs/zip/FilePathZip.java:241`
- `FilePathZip.delete` — `org/h2/store/fs/zip/FilePathZip.java:44`
- `FilePathZip.exists` — `org/h2/store/fs/zip/FilePathZip.java:49`
- `FilePathZip.getParent` — `org/h2/store/fs/zip/FilePathZip.java:69`
- `FilePathZip.getPath` — `org/h2/store/fs/zip/FilePathZip.java:27`
- `FilePathZip.getScheme` — `org/h2/store/fs/zip/FilePathZip.java:249`
- `FilePathZip.isAbsolute` — `org/h2/store/fs/zip/FilePathZip.java:75`
- `FilePathZip.isDirectory` — `org/h2/store/fs/zip/FilePathZip.java:86`
- `FilePathZip.isRegularFile` — `org/h2/store/fs/zip/FilePathZip.java:91`
- `FilePathZip.lastModified` — `org/h2/store/fs/zip/FilePathZip.java:64`
- `FilePathZip.moveTo` — `org/h2/store/fs/zip/FilePathZip.java:198`
- `FilePathZip.newDirectoryStream` — `org/h2/store/fs/zip/FilePathZip.java:146`
- `FilePathZip.newOutputStream` — `org/h2/store/fs/zip/FilePathZip.java:193`
- `FilePathZip.open` — `org/h2/store/fs/zip/FilePathZip.java:182`
- `FilePathZip.setReadOnly` — `org/h2/store/fs/zip/FilePathZip.java:129`
- `FilePathZip.size` — `org/h2/store/fs/zip/FilePathZip.java:134`
- `FilePathZip.toRealPath` — `org/h2/store/fs/zip/FilePathZip.java:214`
- `FilePathZip.unwrap` — `org/h2/store/fs/zip/FilePathZip.java:81`

## org.h2.table

### `CTE` — `org/h2/table/CTE.java:23`

- `CTE.canDrop` — `org/h2/table/CTE.java:62`
- `CTE.getCreateSQL` — `org/h2/table/CTE.java:57`
- `CTE.getParameters` — `org/h2/table/CTE.java:85`
- `CTE.getQuerySQL` — `org/h2/table/CTE.java:76`
- `CTE.getQueryScope` — `org/h2/table/CTE.java:90`
- `CTE.getRecursiveResult` — `org/h2/table/CTE.java:113`
- `CTE.getSQL` — `org/h2/table/CTE.java:72`
- `CTE.getTableType` — `org/h2/table/CTE.java:67`
- `CTE.getTopQuery` — `org/h2/table/CTE.java:52`
- `CTE.isDeterministic` — `org/h2/table/CTE.java:99`
- `CTE.isRecursive` — `org/h2/table/CTE.java:94`
- `CTE.setRecursiveResult` — `org/h2/table/CTE.java:106`

### `Column` — `org/h2/table/Column.java:40`

- `Column.convert` — `org/h2/table/Column.java:182`
- `Column.copy` — `org/h2/table/Column.java:846`
- `Column.equals` — `org/h2/table/Column.java:144`
- `Column.getClone` — `org/h2/table/Column.java:169`
- `Column.getColumnId` — `org/h2/table/Column.java:308`
- `Column.getComment` — `org/h2/table/Column.java:750`
- `Column.getCreateSQL` — `org/h2/table/Column.java:534`
- `Column.getCreateSQLWithoutName` — `org/h2/table/Column.java:530`
- `Column.getDefaultExpression` — `org/h2/table/Column.java:599`
- `Column.getDefaultSQL` — `org/h2/table/Column.java:735`
- `Column.getDomain` — `org/h2/table/Column.java:359`
- `Column.getEffectiveDefaultExpression` — `org/h2/table/Column.java:604`
- `Column.getEffectiveOnUpdateExpression` — `org/h2/table/Column.java:624`
- `Column.getIdentityOptions` — `org/h2/table/Column.java:670`
- `Column.getName` — `org/h2/table/Column.java:333`
- `Column.getOnUpdateExpression` — `org/h2/table/Column.java:619`
- `Column.getOnUpdateSQL` — `org/h2/table/Column.java:741`
- `Column.getSQL` — `org/h2/table/Column.java:313`
- `Column.getSQLWithTable` — `org/h2/table/Column.java:329`
- `Column.getSelectivity` — `org/h2/table/Column.java:720`
- `Column.getSequence` — `org/h2/table/Column.java:710`
- `Column.getTable` — `org/h2/table/Column.java:278`
- `Column.getType` — `org/h2/table/Column.java:338`
- `Column.getVisible` — `org/h2/table/Column.java:350`

### `ColumnResolver` — `org/h2/table/ColumnResolver.java:17`

- `ColumnResolver.findColumn` — `org/h2/table/ColumnResolver.java:43`
- `ColumnResolver.getColumnName` — `org/h2/table/ColumnResolver.java:51`
- `ColumnResolver.getColumns` — `org/h2/table/ColumnResolver.java:33`
- `ColumnResolver.getRowIdColumn` — `org/h2/table/ColumnResolver.java:79`
- `ColumnResolver.getSchemaName` — `org/h2/table/ColumnResolver.java:88`
- `ColumnResolver.getSelect` — `org/h2/table/ColumnResolver.java:114`
- `ColumnResolver.getSystemColumns` — `org/h2/table/ColumnResolver.java:70`
- `ColumnResolver.getTableAlias` — `org/h2/table/ColumnResolver.java:24`
- `ColumnResolver.getTableFilter` — `org/h2/table/ColumnResolver.java:105`
- `ColumnResolver.getValue` — `org/h2/table/ColumnResolver.java:98`
- `ColumnResolver.hasDerivedColumnList` — `org/h2/table/ColumnResolver.java:61`
- `ColumnResolver.optimize` — `org/h2/table/ColumnResolver.java:125`

### `ColumnTemplate` — `org/h2/table/ColumnTemplate.java:15`

- `ColumnTemplate.getDefaultExpression` — `org/h2/table/ColumnTemplate.java:31`
- `ColumnTemplate.getDefaultSQL` — `org/h2/table/ColumnTemplate.java:35`
- `ColumnTemplate.getDomain` — `org/h2/table/ColumnTemplate.java:17`
- `ColumnTemplate.getEffectiveDefaultExpression` — `org/h2/table/ColumnTemplate.java:33`
- `ColumnTemplate.getEffectiveOnUpdateExpression` — `org/h2/table/ColumnTemplate.java:49`
- `ColumnTemplate.getOnUpdateExpression` — `org/h2/table/ColumnTemplate.java:47`
- `ColumnTemplate.getOnUpdateSQL` — `org/h2/table/ColumnTemplate.java:51`
- `ColumnTemplate.prepareExpressions` — `org/h2/table/ColumnTemplate.java:59`
- `ColumnTemplate.setDefaultExpression` — `org/h2/table/ColumnTemplate.java:29`
- `ColumnTemplate.setDomain` — `org/h2/table/ColumnTemplate.java:19`
- `ColumnTemplate.setOnUpdateExpression` — `org/h2/table/ColumnTemplate.java:45`

### `DataChangeDeltaTable` — `org/h2/table/DataChangeDeltaTable.java:21`

- `DataChangeDeltaTable.canGetRowCount` — `org/h2/table/DataChangeDeltaTable.java:100`
- `DataChangeDeltaTable.collectInsertedFinalRow` — `org/h2/table/DataChangeDeltaTable.java:59`
- `DataChangeDeltaTable.getResult` — `org/h2/table/DataChangeDeltaTable.java:115`
- `DataChangeDeltaTable.getRowCount` — `org/h2/table/DataChangeDeltaTable.java:105`
- `DataChangeDeltaTable.getRowCountApproximation` — `org/h2/table/DataChangeDeltaTable.java:110`
- `DataChangeDeltaTable.getSQL` — `org/h2/table/DataChangeDeltaTable.java:125`
- `DataChangeDeltaTable.isDeterministic` — `org/h2/table/DataChangeDeltaTable.java:130`

### `DerivedTable` — `org/h2/table/DerivedTable.java:24`

- `DerivedTable.canDrop` — `org/h2/table/DerivedTable.java:73`
- `DerivedTable.getCreateSQL` — `org/h2/table/DerivedTable.java:88`
- `DerivedTable.getQueryScope` — `org/h2/table/DerivedTable.java:98`
- `DerivedTable.getSQL` — `org/h2/table/DerivedTable.java:93`
- `DerivedTable.getTableType` — `org/h2/table/DerivedTable.java:78`
- `DerivedTable.getTopQuery` — `org/h2/table/DerivedTable.java:83`
- `DerivedTable.isQueryComparable` — `org/h2/table/DerivedTable.java:67`

### `DualTable` — `org/h2/table/DualTable.java:16`

- `DualTable.canGetRowCount` — `org/h2/table/DualTable.java:40`
- `DualTable.getMaxDataModificationId` — `org/h2/table/DualTable.java:60`
- `DualTable.getRowCount` — `org/h2/table/DualTable.java:45`
- `DualTable.getRowCountApproximation` — `org/h2/table/DualTable.java:65`
- `DualTable.getSQL` — `org/h2/table/DualTable.java:35`
- `DualTable.getScanIndex` — `org/h2/table/DualTable.java:55`
- `DualTable.getTableType` — `org/h2/table/DualTable.java:50`
- `DualTable.isDeterministic` — `org/h2/table/DualTable.java:70`

### `FunctionTable` — `org/h2/table/FunctionTable.java:17`

- `FunctionTable.canGetRowCount` — `org/h2/table/FunctionTable.java:35`
- `FunctionTable.getResult` — `org/h2/table/FunctionTable.java:50`
- `FunctionTable.getRowCount` — `org/h2/table/FunctionTable.java:40`
- `FunctionTable.getRowCountApproximation` — `org/h2/table/FunctionTable.java:45`
- `FunctionTable.getSQL` — `org/h2/table/FunctionTable.java:55`
- `FunctionTable.isDeterministic` — `org/h2/table/FunctionTable.java:65`

### `IndexColumn` — `org/h2/table/IndexColumn.java:16`

- `IndexColumn.getSQL` — `org/h2/table/IndexColumn.java:149`
- `IndexColumn.mapColumns` — `org/h2/table/IndexColumn.java:182`
- `IndexColumn.toString` — `org/h2/table/IndexColumn.java:189`
- `IndexColumn.wrap` — `org/h2/table/IndexColumn.java:168`
- `IndexColumn.writeColumns` — `org/h2/table/IndexColumn.java:50`

### `IndexHints` — `org/h2/table/IndexHints.java:21`

- `IndexHints.allowIndex` — `org/h2/table/IndexHints.java:54`
- `IndexHints.createUseIndexHints` — `org/h2/table/IndexHints.java:35`
- `IndexHints.getAllowedIndexes` — `org/h2/table/IndexHints.java:39`
- `IndexHints.toString` — `org/h2/table/IndexHints.java:44`

### `InformationSchemaTable` — `org/h2/table/InformationSchemaTable.java:78`

- `InformationSchemaTable.canGetRowCount` — `org/h2/table/InformationSchemaTable.java:3057`
- `InformationSchemaTable.generateRows` — `org/h2/table/InformationSchemaTable.java:881`
- `InformationSchemaTable.getMaxDataModificationId` — `org/h2/table/InformationSchemaTable.java:2974`
- `InformationSchemaTable.getRowCount` — `org/h2/table/InformationSchemaTable.java:2993`
- `InformationSchemaTable.getRowCountApproximation` — `org/h2/table/InformationSchemaTable.java:2998`
- `InformationSchemaTable.isView` — `org/h2/table/InformationSchemaTable.java:2988`

### `InformationSchemaTableLegacy` — `org/h2/table/InformationSchemaTableLegacy.java:81`

- `InformationSchemaTableLegacy.generateRows` — `org/h2/table/InformationSchemaTableLegacy.java:731`
- `InformationSchemaTableLegacy.getMaxDataModificationId` — `org/h2/table/InformationSchemaTableLegacy.java:2310`

### `MaterializedView` — `org/h2/table/MaterializedView.java:26`

- `MaterializedView.addDependencies` — `org/h2/table/MaterializedView.java:160`
- `MaterializedView.addIndex` — `org/h2/table/MaterializedView.java:70`
- `MaterializedView.addRow` — `org/h2/table/MaterializedView.java:102`
- `MaterializedView.canDrop` — `org/h2/table/MaterializedView.java:210`
- `MaterializedView.canGetRowCount` — `org/h2/table/MaterializedView.java:122`
- `MaterializedView.canReference` — `org/h2/table/MaterializedView.java:132`
- `MaterializedView.checkSupportAlter` — `org/h2/table/MaterializedView.java:107`
- `MaterializedView.close` — `org/h2/table/MaterializedView.java:65`
- `MaterializedView.getBestPlanItem` — `org/h2/table/MaterializedView.java:81`
- `MaterializedView.getCreateSQL` — `org/h2/table/MaterializedView.java:175`
- `MaterializedView.getCreateSQLForCopy` — `org/h2/table/MaterializedView.java:170`
- `MaterializedView.getDropSQL` — `org/h2/table/MaterializedView.java:165`
- `MaterializedView.getIndexes` — `org/h2/table/MaterializedView.java:137`
- `MaterializedView.getMaxDataModificationId` — `org/h2/table/MaterializedView.java:241`
- `MaterializedView.getQuerySQL` — `org/h2/table/MaterializedView.java:236`
- `MaterializedView.getRowCount` — `org/h2/table/MaterializedView.java:117`
- `MaterializedView.getRowCountApproximation` — `org/h2/table/MaterializedView.java:127`
- `MaterializedView.getSQL` — `org/h2/table/MaterializedView.java:228`
- `MaterializedView.getScanIndex` — `org/h2/table/MaterializedView.java:142`
- `MaterializedView.getSelect` — `org/h2/table/MaterializedView.java:60`
- `MaterializedView.getTableType` — `org/h2/table/MaterializedView.java:215`
- `MaterializedView.getUnderlyingTable` — `org/h2/table/MaterializedView.java:56`
- `MaterializedView.isDeterministic` — `org/h2/table/MaterializedView.java:155`
- `MaterializedView.isInsertable` — `org/h2/table/MaterializedView.java:92`

### `MetaTable` — `org/h2/table/MetaTable.java:32`

- `MetaTable.addIndex` — `org/h2/table/MetaTable.java:115`
- `MetaTable.addRow` — `org/h2/table/MetaTable.java:228`
- `MetaTable.canDrop` — `org/h2/table/MetaTable.java:285`
- `MetaTable.canGetRowCount` — `org/h2/table/MetaTable.java:280`
- `MetaTable.canReference` — `org/h2/table/MetaTable.java:315`
- `MetaTable.checkRename` — `org/h2/table/MetaTable.java:260`
- `MetaTable.checkSupportAlter` — `org/h2/table/MetaTable.java:265`
- `MetaTable.close` — `org/h2/table/MetaTable.java:238`
- `MetaTable.generateRows` — `org/h2/table/MetaTable.java:215`
- `MetaTable.getCreateSQL` — `org/h2/table/MetaTable.java:110`
- `MetaTable.getIndexes` — `org/h2/table/MetaTable.java:300`
- `MetaTable.getRowCount` — `org/h2/table/MetaTable.java:275`
- `MetaTable.getRowCountApproximation` — `org/h2/table/MetaTable.java:305`
- `MetaTable.getScanIndex` — `org/h2/table/MetaTable.java:295`
- `MetaTable.getTableType` — `org/h2/table/MetaTable.java:290`
- `MetaTable.isDeterministic` — `org/h2/table/MetaTable.java:310`
- `MetaTable.isInsertable` — `org/h2/table/MetaTable.java:218`
- `MetaTable.removeChildrenAndResources` — `org/h2/table/MetaTable.java:233`
- `MetaTable.removeRow` — `org/h2/table/MetaTable.java:223`
- `MetaTable.truncate` — `org/h2/table/MetaTable.java:270`

### `Plan` — `org/h2/table/Plan.java:22`

- `Plan.calculateCost` — `org/h2/table/Plan.java:103`
- `Plan.getFilters` — `org/h2/table/Plan.java:72`
- `Plan.getItem` — `org/h2/table/Plan.java:63`
- `Plan.removeUnusableIndexConditions` — `org/h2/table/Plan.java:79`

### `PlanItem` — `org/h2/table/PlanItem.java:14`

- `PlanItem.getIndex` — `org/h2/table/PlanItem.java:38`

### `QueryExpressionTable` — `org/h2/table/QueryExpressionTable.java:35`

- `QueryExpressionTable.addDependencies` — `org/h2/table/QueryExpressionTable.java:295`
- `QueryExpressionTable.addIndex` — `org/h2/table/QueryExpressionTable.java:159`
- `QueryExpressionTable.addRow` — `org/h2/table/QueryExpressionTable.java:208`
- `QueryExpressionTable.canGetRowCount` — `org/h2/table/QueryExpressionTable.java:228`
- `QueryExpressionTable.canReference` — `org/h2/table/QueryExpressionTable.java:254`
- `QueryExpressionTable.checkSupportAlter` — `org/h2/table/QueryExpressionTable.java:213`
- `QueryExpressionTable.close` — `org/h2/table/QueryExpressionTable.java:154`
- `QueryExpressionTable.createQueryColumnTemplateList` — `org/h2/table/QueryExpressionTable.java:94`
- `QueryExpressionTable.equals` — `org/h2/table/QueryExpressionTable.java:61`
- `QueryExpressionTable.getBestPlanItem` — `org/h2/table/QueryExpressionTable.java:170`
- `QueryExpressionTable.getIndexes` — `org/h2/table/QueryExpressionTable.java:259`
- `QueryExpressionTable.getMaxDataModificationId` — `org/h2/table/QueryExpressionTable.java:264`
- `QueryExpressionTable.getParameterOffset` — `org/h2/table/QueryExpressionTable.java:244`
- `QueryExpressionTable.getQuery` — `org/h2/table/QueryExpressionTable.java:147`
- `QueryExpressionTable.getQueryScope` — `org/h2/table/QueryExpressionTable.java:311`
- `QueryExpressionTable.getRowCount` — `org/h2/table/QueryExpressionTable.java:223`
- `QueryExpressionTable.getRowCountApproximation` — `org/h2/table/QueryExpressionTable.java:233`
- `QueryExpressionTable.getScanIndex` — `org/h2/table/QueryExpressionTable.java:277`
- `QueryExpressionTable.getTopQuery` — `org/h2/table/QueryExpressionTable.java:151`
- `QueryExpressionTable.hashCode` — `org/h2/table/QueryExpressionTable.java:52`
- `QueryExpressionTable.isDeterministic` — `org/h2/table/QueryExpressionTable.java:290`
- `QueryExpressionTable.isInsertable` — `org/h2/table/QueryExpressionTable.java:198`
- `QueryExpressionTable.isQueryComparable` — `org/h2/table/QueryExpressionTable.java:188`
- `QueryExpressionTable.isView` — `org/h2/table/QueryExpressionTable.java:165`

### `RangeTable` — `org/h2/table/RangeTable.java:23`

- `RangeTable.canGetRowCount` — `org/h2/table/RangeTable.java:73`
- `RangeTable.getIndexes` — `org/h2/table/RangeTable.java:105`
- `RangeTable.getMax` — `org/h2/table/RangeTable.java:130`
- `RangeTable.getMaxDataModificationId` — `org/h2/table/RangeTable.java:161`
- `RangeTable.getMin` — `org/h2/table/RangeTable.java:119`
- `RangeTable.getRowCount` — `org/h2/table/RangeTable.java:78`
- `RangeTable.getRowCountApproximation` — `org/h2/table/RangeTable.java:166`
- `RangeTable.getSQL` — `org/h2/table/RangeTable.java:62`
- `RangeTable.getScanIndex` — `org/h2/table/RangeTable.java:100`
- `RangeTable.getStep` — `org/h2/table/RangeTable.java:141`
- `RangeTable.getTableType` — `org/h2/table/RangeTable.java:95`
- `RangeTable.isDeterministic` — `org/h2/table/RangeTable.java:171`

### `ShadowTable` — `org/h2/table/ShadowTable.java:16`

- `ShadowTable.canGetRowCount` — `org/h2/table/ShadowTable.java:34`
- `ShadowTable.getResult` — `org/h2/table/ShadowTable.java:24`
- `ShadowTable.getRowCount` — `org/h2/table/ShadowTable.java:39`
- `ShadowTable.getRowCountApproximation` — `org/h2/table/ShadowTable.java:44`
- `ShadowTable.isDeterministic` — `org/h2/table/ShadowTable.java:29`

### `Table` — `org/h2/table/Table.java:52`

- `Table.addConstraint` — `org/h2/table/Table.java:1109`
- `Table.addDependencies` — `org/h2/table/Table.java:417`
- `Table.addDependentMaterializedView` — `org/h2/table/Table.java:1091`
- `Table.addDependentView` — `org/h2/table/Table.java:1082`
- `Table.addIndex` — `org/h2/table/Table.java:171`
- `Table.addRow` — `org/h2/table/Table.java:232`
- `Table.addSequence` — `org/h2/table/Table.java:1124`
- `Table.addSynonym` — `org/h2/table/Table.java:1100`
- `Table.addTrigger` — `org/h2/table/Table.java:1133`
- `Table.canDrop` — `org/h2/table/Table.java:370`
- `Table.canGetRowCount` — `org/h2/table/Table.java:354`
- `Table.canReference` — `org/h2/table/Table.java:361`
- `Table.canTruncate` — `org/h2/table/Table.java:1251`
- `Table.checkDeadlock` — `org/h2/table/Table.java:1379`
- `Table.checkSupportAlter` — `org/h2/table/Table.java:253`
- `Table.checkWritingAllowed` — `org/h2/table/Table.java:1415`
- `Table.close` — `org/h2/table/Table.java:148`
- `Table.compareValues` — `org/h2/table/Table.java:1402`
- `Table.convertInsertRow` — `org/h2/table/Table.java:922`
- `Table.convertUpdateRow` — `org/h2/table/Table.java:972`
- `Table.createRow` — `org/h2/table/Table.java:681`
- `Table.doesColumnExist` — `org/h2/table/Table.java:814`
- `Table.dropMultipleColumnsConstraintsAndIndexes` — `org/h2/table/Table.java:619`
- `Table.findColumn` — `org/h2/table/Table.java:804`

### `TableBase` — `org/h2/table/TableBase.java:24`

- `TableBase.getCreateSQL` — `org/h2/table/TableBase.java:85`
- `TableBase.getCreateSQLForMeta` — `org/h2/table/TableBase.java:80`
- `TableBase.getDropSQL` — `org/h2/table/TableBase.java:73`
- `TableBase.getMainIndexColumn` — `org/h2/table/TableBase.java:43`
- `TableBase.isGlobalTemporary` — `org/h2/table/TableBase.java:145`

### `TableFilter` — `org/h2/table/TableFilter.java:47`

- `TableFilter.accept` — `org/h2/table/TableFilter.java:1355`
- `TableFilter.addCommonJoinColumnToExclude` — `org/h2/table/TableFilter.java:1243`
- `TableFilter.addCommonJoinColumns` — `org/h2/table/TableFilter.java:1228`
- `TableFilter.addFilter` — `org/h2/table/TableFilter.java:722`
- `TableFilter.addFilterCondition` — `org/h2/table/TableFilter.java:663`
- `TableFilter.addIndexCondition` — `org/h2/table/TableFilter.java:653`
- `TableFilter.addJoin` — `org/h2/table/TableFilter.java:688`
- `TableFilter.createIndexConditions` — `org/h2/table/TableFilter.java:758`
- `TableFilter.findColumn` — `org/h2/table/TableFilter.java:1059`
- `TableFilter.get` — `org/h2/table/TableFilter.java:570`
- `TableFilter.getBestPlanItem` — `org/h2/table/TableFilter.java:217`
- `TableFilter.getColumn` — `org/h2/table/TableFilter.java:1096`
- `TableFilter.getColumnName` — `org/h2/table/TableFilter.java:1074`
- `TableFilter.getColumns` — `org/h2/table/TableFilter.java:1054`
- `TableFilter.getCommonJoinColumns` — `org/h2/table/TableFilter.java:1255`
- `TableFilter.getCommonJoinColumnsFilter` — `org/h2/table/TableFilter.java:1267`
- `TableFilter.getFilterCondition` — `org/h2/table/TableFilter.java:979`
- `TableFilter.getIndex` — `org/h2/table/TableFilter.java:940`
- `TableFilter.getIndexHints` — `org/h2/table/TableFilter.java:1316`
- `TableFilter.getJoin` — `org/h2/table/TableFilter.java:776`
- `TableFilter.getJoinCondition` — `org/h2/table/TableFilter.java:968`
- `TableFilter.getMasks` — `org/h2/table/TableFilter.java:936`
- `TableFilter.getNestedJoin` — `org/h2/table/TableFilter.java:1287`
- `TableFilter.getOrderInFrom` — `org/h2/table/TableFilter.java:182`

### `TableLink` — `org/h2/table/TableLink.java:48`

- `TableLink.addIndex` — `org/h2/table/TableLink.java:398`
- `TableLink.addRow` — `org/h2/table/TableLink.java:426`
- `TableLink.canDrop` — `org/h2/table/TableLink.java:558`
- `TableLink.canGetRowCount` — `org/h2/table/TableLink.java:553`
- `TableLink.checkSupportAlter` — `org/h2/table/TableLink.java:543`
- `TableLink.checkWritingAllowed` — `org/h2/table/TableLink.java:644`
- `TableLink.close` — `org/h2/table/TableLink.java:432`
- `TableLink.convertInsertRow` — `org/h2/table/TableLink.java:649`
- `TableLink.convertUpdateRow` — `org/h2/table/TableLink.java:654`
- `TableLink.execute` — `org/h2/table/TableLink.java:486`
- `TableLink.getAutocommit` — `org/h2/table/TableLink.java:694`
- `TableLink.getCreateSQL` — `org/h2/table/TableLink.java:359`
- `TableLink.getDropSQL` — `org/h2/table/TableLink.java:353`
- `TableLink.getFetchSize` — `org/h2/table/TableLink.java:704`
- `TableLink.getIdentifierQuoteString` — `org/h2/table/TableLink.java:713`
- `TableLink.getIndexes` — `org/h2/table/TableLink.java:583`
- `TableLink.getMaxDataModificationId` — `org/h2/table/TableLink.java:588`
- `TableLink.getQualifiedTable` — `org/h2/table/TableLink.java:472`
- `TableLink.getRowCount` — `org/h2/table/TableLink.java:443`
- `TableLink.getRowCountApproximation` — `org/h2/table/TableLink.java:618`
- `TableLink.getScanIndex` — `org/h2/table/TableLink.java:404`
- `TableLink.getTableType` — `org/h2/table/TableLink.java:563`
- `TableLink.isDeterministic` — `org/h2/table/TableLink.java:635`
- `TableLink.isInsertable` — `org/h2/table/TableLink.java:409`

### `TableLinkConnection` — `org/h2/table/TableLinkConnection.java:19`

- `TableLinkConnection.equals` — `org/h2/table/TableLinkConnection.java:105`
- `TableLinkConnection.getAutocommit` — `org/h2/table/TableLinkConnection.java:159`
- `TableLinkConnection.hashCode` — `org/h2/table/TableLinkConnection.java:97`
- `TableLinkConnection.open` — `org/h2/table/TableLinkConnection.java:64`
- `TableLinkConnection.setAutoCommit` — `org/h2/table/TableLinkConnection.java:151`

### `TableSynonym` — `org/h2/table/TableSynonym.java:20`

- `TableSynonym.checkRename` — `org/h2/table/TableSynonym.java:84`
- `TableSynonym.getCreateSQL` — `org/h2/table/TableSynonym.java:70`
- `TableSynonym.getCreateSQLForCopy` — `org/h2/table/TableSynonym.java:56`
- `TableSynonym.getDropSQL` — `org/h2/table/TableSynonym.java:79`
- `TableSynonym.getSynonymFor` — `org/h2/table/TableSynonym.java:37`
- `TableSynonym.getSynonymForName` — `org/h2/table/TableSynonym.java:91`
- `TableSynonym.getSynonymForSchema` — `org/h2/table/TableSynonym.java:98`
- `TableSynonym.getType` — `org/h2/table/TableSynonym.java:51`
- `TableSynonym.isInvalid` — `org/h2/table/TableSynonym.java:105`
- `TableSynonym.removeChildrenAndResources` — `org/h2/table/TableSynonym.java:64`
- `TableSynonym.rename` — `org/h2/table/TableSynonym.java:61`
- `TableSynonym.updateData` — `org/h2/table/TableSynonym.java:46`
- `TableSynonym.updateSynonymFor` — `org/h2/table/TableSynonym.java:112`

### `TableType` — `org/h2/table/TableType.java:11`

- `TableType.toString` — `org/h2/table/TableType.java:44`

### `TableValueConstructorTable` — `org/h2/table/TableValueConstructorTable.java:20`

- `TableValueConstructorTable.canGetRowCount` — `org/h2/table/TableValueConstructorTable.java:32`
- `TableValueConstructorTable.getResult` — `org/h2/table/TableValueConstructorTable.java:47`
- `TableValueConstructorTable.getRowCount` — `org/h2/table/TableValueConstructorTable.java:37`
- `TableValueConstructorTable.getRowCountApproximation` — `org/h2/table/TableValueConstructorTable.java:42`
- `TableValueConstructorTable.getSQL` — `org/h2/table/TableValueConstructorTable.java:59`
- `TableValueConstructorTable.isDeterministic` — `org/h2/table/TableValueConstructorTable.java:66`

### `TableView` — `org/h2/table/TableView.java:35`

- `TableView.canDrop` — `org/h2/table/TableView.java:277`
- `TableView.clearIndexCaches` — `org/h2/table/TableView.java:300`
- `TableView.getCreateSQL` — `org/h2/table/TableView.java:235`
- `TableView.getCreateSQLForCopy` — `org/h2/table/TableView.java:229`
- `TableView.getDropSQL` — `org/h2/table/TableView.java:224`
- `TableView.getMaxDataModificationId` — `org/h2/table/TableView.java:327`
- `TableView.getQuerySQL` — `org/h2/table/TableView.java:306`
- `TableView.getQueryScope` — `org/h2/table/TableView.java:311`
- `TableView.getScanIndex` — `org/h2/table/TableView.java:316`
- `TableView.getTableType` — `org/h2/table/TableView.java:282`
- `TableView.getTables` — `org/h2/table/TableView.java:357`
- `TableView.getTopQuery` — `org/h2/table/TableView.java:219`
- `TableView.isDeterministic` — `org/h2/table/TableView.java:350`
- `TableView.isInvalid` — `org/h2/table/TableView.java:214`
- `TableView.recheckOwnerRights` — `org/h2/table/TableView.java:191`
- `TableView.recompile` — `org/h2/table/TableView.java:110`
- `TableView.removeChildrenAndResources` — `org/h2/table/TableView.java:287`
- `TableView.replace` — `org/h2/table/TableView.java:61`

### `VirtualConstructedTable` — `org/h2/table/VirtualConstructedTable.java:17`

- `VirtualConstructedTable.getMaxDataModificationId` — `org/h2/table/VirtualConstructedTable.java:38`
- `VirtualConstructedTable.getResult` — `org/h2/table/VirtualConstructedTable.java:30`
- `VirtualConstructedTable.getScanIndex` — `org/h2/table/VirtualConstructedTable.java:33`

### `VirtualTable` — `org/h2/table/VirtualTable.java:21`

- `VirtualTable.addIndex` — `org/h2/table/VirtualTable.java:38`
- `VirtualTable.addRow` — `org/h2/table/VirtualTable.java:60`
- `VirtualTable.canDrop` — `org/h2/table/VirtualTable.java:85`
- `VirtualTable.canReference` — `org/h2/table/VirtualTable.java:80`
- `VirtualTable.checkRename` — `org/h2/table/VirtualTable.java:95`
- `VirtualTable.checkSupportAlter` — `org/h2/table/VirtualTable.java:65`
- `VirtualTable.close` — `org/h2/table/VirtualTable.java:33`
- `VirtualTable.getCreateSQL` — `org/h2/table/VirtualTable.java:90`
- `VirtualTable.getIndexes` — `org/h2/table/VirtualTable.java:75`
- `VirtualTable.getSQL` — `org/h2/table/VirtualTable.java:28`
- `VirtualTable.getTableType` — `org/h2/table/VirtualTable.java:70`
- `VirtualTable.isInsertable` — `org/h2/table/VirtualTable.java:44`
- `VirtualTable.removeRow` — `org/h2/table/VirtualTable.java:49`
- `VirtualTable.truncate` — `org/h2/table/VirtualTable.java:55`

## org.h2.tools

### `Backup` — `org/h2/tools/Backup.java:34`

- `Backup.execute` — `org/h2/tools/Backup.java:104`
- `Backup.main` — `org/h2/tools/Backup.java:55`
- `Backup.runTool` — `org/h2/tools/Backup.java:65`

### `ChangeFileEncryption` — `org/h2/tools/ChangeFileEncryption.java:32`

- `ChangeFileEncryption.execute` — `org/h2/tools/ChangeFileEncryption.java:129`
- `ChangeFileEncryption.main` — `org/h2/tools/ChangeFileEncryption.java:61`
- `ChangeFileEncryption.runTool` — `org/h2/tools/ChangeFileEncryption.java:76`

### `CompressTool` — `org/h2/tools/CompressTool.java:39`

- `CompressTool.compress` — `org/h2/tools/CompressTool.java:218`
- `CompressTool.createBZip2InputStream` — `org/h2/tools/CompressTool.java:79`
- `CompressTool.createBZip2OutputStream` — `org/h2/tools/CompressTool.java:61`
- `CompressTool.createKanziInputStream` — `org/h2/tools/CompressTool.java:153`
- `CompressTool.createKanziOutputStream` — `org/h2/tools/CompressTool.java:98`
- `CompressTool.expand` — `org/h2/tools/CompressTool.java:248`
- `CompressTool.getInstance` — `org/h2/tools/CompressTool.java:204`
- `CompressTool.getVariableIntLength` — `org/h2/tools/CompressTool.java:360`
- `CompressTool.readVariableInt` — `org/h2/tools/CompressTool.java:296`
- `CompressTool.wrapInputStream` — `org/h2/tools/CompressTool.java:501`
- `CompressTool.wrapOutputStream` — `org/h2/tools/CompressTool.java:436`
- `CompressTool.writeVariableInt` — `org/h2/tools/CompressTool.java:325`

### `CompressionType` — `org/h2/tools/CompressionType.java:13`

- `CompressionType.from` — `org/h2/tools/CompressionType.java:55`

### `Console` — `org/h2/tools/Console.java:22`

- `Console.main` — `org/h2/tools/Console.java:67`
- `Console.runTool` — `org/h2/tools/Console.java:85`
- `Console.shutdown` — `org/h2/tools/Console.java:295`

### `ConvertTraceFile` — `org/h2/tools/ConvertTraceFile.java:26`

- `ConvertTraceFile.compareTo` — `org/h2/tools/ConvertTraceFile.java:41`
- `ConvertTraceFile.main` — `org/h2/tools/ConvertTraceFile.java:73`
- `ConvertTraceFile.runTool` — `org/h2/tools/ConvertTraceFile.java:83`

### `CreateCluster` — `org/h2/tools/CreateCluster.java:26`

- `CreateCluster.execute` — `org/h2/tools/CreateCluster.java:101`
- `CreateCluster.main` — `org/h2/tools/CreateCluster.java:49`
- `CreateCluster.runTool` — `org/h2/tools/CreateCluster.java:59`

### `Csv` — `org/h2/tools/Csv.java:49`

- `Csv.close` — `org/h2/tools/Csv.java:639`
- `Csv.getBinaryColumns` — `org/h2/tools/Csv.java:909`
- `Csv.getCaseSensitiveColumnNames` — `org/h2/tools/Csv.java:687`
- `Csv.getEscapeCharacter` — `org/h2/tools/Csv.java:782`
- `Csv.getFieldDelimiter` — `org/h2/tools/Csv.java:743`
- `Csv.getFieldSeparatorRead` — `org/h2/tools/Csv.java:705`
- `Csv.getFieldSeparatorWrite` — `org/h2/tools/Csv.java:668`
- `Csv.getLineCommentCharacter` — `org/h2/tools/Csv.java:724`
- `Csv.getLineSeparator` — `org/h2/tools/Csv.java:803`
- `Csv.getNullString` — `org/h2/tools/Csv.java:841`
- `Csv.getPreserveWhitespace` — `org/h2/tools/Csv.java:859`
- `Csv.getWriteColumnHeader` — `org/h2/tools/Csv.java:877`
- `Csv.isQuotedNulls` — `org/h2/tools/Csv.java:822`
- `Csv.read` — `org/h2/tools/Csv.java:212`
- `Csv.readRow` — `org/h2/tools/Csv.java:584`
- `Csv.reset` — `org/h2/tools/Csv.java:650`
- `Csv.setBinaryColumns` — `org/h2/tools/Csv.java:891`
- `Csv.setCaseSensitiveColumnNames` — `org/h2/tools/Csv.java:678`
- `Csv.setEscapeCharacter` — `org/h2/tools/Csv.java:773`
- `Csv.setFieldDelimiter` — `org/h2/tools/Csv.java:734`
- `Csv.setFieldSeparatorRead` — `org/h2/tools/Csv.java:696`
- `Csv.setFieldSeparatorWrite` — `org/h2/tools/Csv.java:659`
- `Csv.setLineCommentCharacter` — `org/h2/tools/Csv.java:715`
- `Csv.setLineSeparator` — `org/h2/tools/Csv.java:794`

### `DeleteDbFiles` — `org/h2/tools/DeleteDbFiles.java:21`

- `DeleteDbFiles.execute` — `org/h2/tools/DeleteDbFiles.java:79`
- `DeleteDbFiles.main` — `org/h2/tools/DeleteDbFiles.java:40`
- `DeleteDbFiles.runTool` — `org/h2/tools/DeleteDbFiles.java:50`

### `DirectRecover` — `org/h2/tools/DirectRecover.java:124`

- `DirectRecover.close` — `org/h2/tools/DirectRecover.java:462`
- `DirectRecover.execute` — `org/h2/tools/DirectRecover.java:759`
- `DirectRecover.finish` — `org/h2/tools/DirectRecover.java:178`
- `DirectRecover.getAvailableCompressionTypes` — `org/h2/tools/DirectRecover.java:723`
- `DirectRecover.getCompressionType` — `org/h2/tools/DirectRecover.java:747`
- `DirectRecover.isCompressionAvailable` — `org/h2/tools/DirectRecover.java:693`
- `DirectRecover.main` — `org/h2/tools/DirectRecover.java:198`
- `DirectRecover.runTool` — `org/h2/tools/DirectRecover.java:216`
- `DirectRecover.setCompressionType` — `org/h2/tools/DirectRecover.java:738`
- `DirectRecover.update` — `org/h2/tools/DirectRecover.java:145`

### `GUIConsole` — `org/h2/tools/GUIConsole.java:42`

- `GUIConsole.actionPerformed` — `org/h2/tools/GUIConsole.java:492`
- `GUIConsole.mouseClicked` — `org/h2/tools/GUIConsole.java:516`
- `GUIConsole.mouseEntered` — `org/h2/tools/GUIConsole.java:526`
- `GUIConsole.mouseExited` — `org/h2/tools/GUIConsole.java:534`
- `GUIConsole.mousePressed` — `org/h2/tools/GUIConsole.java:542`
- `GUIConsole.mouseReleased` — `org/h2/tools/GUIConsole.java:550`
- `GUIConsole.shutdown` — `org/h2/tools/GUIConsole.java:98`
- `GUIConsole.windowActivated` — `org/h2/tools/GUIConsole.java:577`
- `GUIConsole.windowClosed` — `org/h2/tools/GUIConsole.java:585`
- `GUIConsole.windowClosing` — `org/h2/tools/GUIConsole.java:558`
- `GUIConsole.windowDeactivated` — `org/h2/tools/GUIConsole.java:593`
- `GUIConsole.windowDeiconified` — `org/h2/tools/GUIConsole.java:601`
- `GUIConsole.windowIconified` — `org/h2/tools/GUIConsole.java:609`
- `GUIConsole.windowOpened` — `org/h2/tools/GUIConsole.java:617`

### `MultiDimension` — `org/h2/tools/MultiDimension.java:20`

- `MultiDimension.compare` — `org/h2/tools/MultiDimension.java:269`
- `MultiDimension.deinterleave` — `org/h2/tools/MultiDimension.java:140`
- `MultiDimension.generatePreparedQuery` — `org/h2/tools/MultiDimension.java:158`
- `MultiDimension.getInstance` — `org/h2/tools/MultiDimension.java:37`
- `MultiDimension.getMaxValue` — `org/h2/tools/MultiDimension.java:67`
- `MultiDimension.getResult` — `org/h2/tools/MultiDimension.java:182`
- `MultiDimension.interleave` — `org/h2/tools/MultiDimension.java:89`
- `MultiDimension.normalize` — `org/h2/tools/MultiDimension.java:51`

### `Recover` — `org/h2/tools/Recover.java:74`

- `Recover.checkPowerOff` — `org/h2/tools/Recover.java:857`
- `Recover.checkWritingAllowed` — `org/h2/tools/Recover.java:865`
- `Recover.execute` — `org/h2/tools/Recover.java:239`
- `Recover.getCompareMode` — `org/h2/tools/Recover.java:918`
- `Recover.getDatabasePath` — `org/h2/tools/Recover.java:841`
- `Recover.getLobFileListCache` — `org/h2/tools/Recover.java:889`
- `Recover.getLobStorage` — `org/h2/tools/Recover.java:905`
- `Recover.getLobSyncObject` — `org/h2/tools/Recover.java:881`
- `Recover.getMaxLengthInplaceLob` — `org/h2/tools/Recover.java:873`
- `Recover.getTempFileDeleter` — `org/h2/tools/Recover.java:897`
- `Recover.hasMoreElements` — `org/h2/tools/Recover.java:191`
- `Recover.main` — `org/h2/tools/Recover.java:110`
- `Recover.nextElement` — `org/h2/tools/Recover.java:196`
- `Recover.openFile` — `org/h2/tools/Recover.java:849`
- `Recover.readBlobMap` — `org/h2/tools/Recover.java:162`
- `Recover.readClobMap` — `org/h2/tools/Recover.java:213`
- `Recover.readLob` — `org/h2/tools/Recover.java:913`
- `Recover.runTool` — `org/h2/tools/Recover.java:133`

### `Restore` — `org/h2/tools/Restore.java:26`

- `Restore.execute` — `org/h2/tools/Restore.java:143`
- `Restore.main` — `org/h2/tools/Restore.java:47`
- `Restore.runTool` — `org/h2/tools/Restore.java:57`

### `RunScript` — `org/h2/tools/RunScript.java:31`

- `RunScript.execute` — `org/h2/tools/RunScript.java:160`
- `RunScript.main` — `org/h2/tools/RunScript.java:65`
- `RunScript.runTool` — `org/h2/tools/RunScript.java:93`

### `Script` — `org/h2/tools/Script.java:18`

- `Script.main` — `org/h2/tools/Script.java:43`
- `Script.process` — `org/h2/tools/Script.java:119`
- `Script.runTool` — `org/h2/tools/Script.java:53`

### `Server` — `org/h2/tools/Server.java:27`

- `Server.createPgServer` — `org/h2/tools/Server.java:539`
- `Server.createTcpServer` — `org/h2/tools/Server.java:511`
- `Server.createWebServer` — `org/h2/tools/Server.java:466`
- `Server.getPort` — `org/h2/tools/Server.java:640`
- `Server.getService` — `org/h2/tools/Server.java:681`
- `Server.getStatus` — `org/h2/tools/Server.java:426`
- `Server.getURL` — `org/h2/tools/Server.java:631`
- `Server.isRunning` — `org/h2/tools/Server.java:612`
- `Server.main` — `org/h2/tools/Server.java:139`
- `Server.openBrowser` — `org/h2/tools/Server.java:691`
- `Server.run` — `org/h2/tools/Server.java:648`
- `Server.runTool` — `org/h2/tools/Server.java:249`
- `Server.setShutdownHandler` — `org/h2/tools/Server.java:660`
- `Server.shutdown` — `org/h2/tools/Server.java:668`
- `Server.shutdownTcpServer` — `org/h2/tools/Server.java:416`
- `Server.start` — `org/h2/tools/Server.java:548`
- `Server.startWebServer` — `org/h2/tools/Server.java:783`
- `Server.stop` — `org/h2/tools/Server.java:619`

### `Shell` — `org/h2/tools/Shell.java:36`

- `Shell.main` — `org/h2/tools/Shell.java:79`
- `Shell.run` — `org/h2/tools/Shell.java:443`
- `Shell.runTool` — `org/h2/tools/Shell.java:121`
- `Shell.setErr` — `org/h2/tools/Shell.java:93`
- `Shell.setIn` — `org/h2/tools/Shell.java:102`
- `Shell.setInReader` — `org/h2/tools/Shell.java:111`

### `SimpleResultSet` — `org/h2/tools/SimpleResultSet.java:62`

- `SimpleResultSet.absolute` — `org/h2/tools/SimpleResultSet.java:2229`
- `SimpleResultSet.addColumn` — `org/h2/tools/SimpleResultSet.java:100`
- `SimpleResultSet.addRow` — `org/h2/tools/SimpleResultSet.java:133`
- `SimpleResultSet.afterLast` — `org/h2/tools/SimpleResultSet.java:2069`
- `SimpleResultSet.beforeFirst` — `org/h2/tools/SimpleResultSet.java:242`
- `SimpleResultSet.cancelRowUpdates` — `org/h2/tools/SimpleResultSet.java:2077`
- `SimpleResultSet.clearWarnings` — `org/h2/tools/SimpleResultSet.java:317`
- `SimpleResultSet.close` — `org/h2/tools/SimpleResultSet.java:199`
- `SimpleResultSet.deleteRow` — `org/h2/tools/SimpleResultSet.java:2085`
- `SimpleResultSet.findColumn` — `org/h2/tools/SimpleResultSet.java:272`
- `SimpleResultSet.first` — `org/h2/tools/SimpleResultSet.java:2133`
- `SimpleResultSet.free` — `org/h2/tools/SimpleResultSet.java:2473`
- `SimpleResultSet.getArray` — `org/h2/tools/SimpleResultSet.java:330`
- `SimpleResultSet.getAsciiStream` — `org/h2/tools/SimpleResultSet.java:350`
- `SimpleResultSet.getAutoClose` — `org/h2/tools/SimpleResultSet.java:2363`
- `SimpleResultSet.getBaseType` — `org/h2/tools/SimpleResultSet.java:2420`
- `SimpleResultSet.getBaseTypeName` — `org/h2/tools/SimpleResultSet.java:2430`
- `SimpleResultSet.getBigDecimal` — `org/h2/tools/SimpleResultSet.java:369`
- `SimpleResultSet.getBinaryStream` — `org/h2/tools/SimpleResultSet.java:415`
- `SimpleResultSet.getBlob` — `org/h2/tools/SimpleResultSet.java:448`
- `SimpleResultSet.getBoolean` — `org/h2/tools/SimpleResultSet.java:472`
- `SimpleResultSet.getByte` — `org/h2/tools/SimpleResultSet.java:514`
- `SimpleResultSet.getBytes` — `org/h2/tools/SimpleResultSet.java:540`
- `SimpleResultSet.getCatalogName` — `org/h2/tools/SimpleResultSet.java:1992`

### `SimpleRowSource` — `org/h2/tools/SimpleRowSource.java:14`

- `SimpleRowSource.close` — `org/h2/tools/SimpleRowSource.java:27`
- `SimpleRowSource.readRow` — `org/h2/tools/SimpleRowSource.java:22`
- `SimpleRowSource.reset` — `org/h2/tools/SimpleRowSource.java:34`

### `TriggerAdapter` — `org/h2/tools/TriggerAdapter.java:18`

- `TriggerAdapter.fire` — `org/h2/tools/TriggerAdapter.java:81`
- `TriggerAdapter.init` — `org/h2/tools/TriggerAdapter.java:70`

### `Upgrade` — `org/h2/tools/Upgrade.java:37`

- `Upgrade.getResourceAsStream` — `org/h2/tools/Upgrade.java:297`
- `Upgrade.loadH2` — `org/h2/tools/Upgrade.java:250`
- `Upgrade.unloadH2` — `org/h2/tools/Upgrade.java:313`
- `Upgrade.upgrade` — `org/h2/tools/Upgrade.java:166`

### `ZeroBytesEOFInputStream` — `org/h2/tools/ZeroBytesEOFInputStream.java:17`

- `ZeroBytesEOFInputStream.available` — `org/h2/tools/ZeroBytesEOFInputStream.java:99`
- `ZeroBytesEOFInputStream.close` — `org/h2/tools/ZeroBytesEOFInputStream.java:104`
- `ZeroBytesEOFInputStream.mark` — `org/h2/tools/ZeroBytesEOFInputStream.java:109`
- `ZeroBytesEOFInputStream.markSupported` — `org/h2/tools/ZeroBytesEOFInputStream.java:121`
- `ZeroBytesEOFInputStream.read` — `org/h2/tools/ZeroBytesEOFInputStream.java:33`
- `ZeroBytesEOFInputStream.reset` — `org/h2/tools/ZeroBytesEOFInputStream.java:114`
- `ZeroBytesEOFInputStream.skip` — `org/h2/tools/ZeroBytesEOFInputStream.java:94`

## org.h2.util

### `AbbaDetector` — `org/h2/util/AbbaDetector.java:18`

- `AbbaDetector.begin` — `org/h2/util/AbbaDetector.java:43`

### `AbbaLockingDetector` — `org/h2/util/AbbaLockingDetector.java:23`

- `AbbaLockingDetector.reset` — `org/h2/util/AbbaLockingDetector.java:55`
- `AbbaLockingDetector.run` — `org/h2/util/AbbaLockingDetector.java:79`
- `AbbaLockingDetector.startCollecting` — `org/h2/util/AbbaLockingDetector.java:45`
- `AbbaLockingDetector.stopCollecting` — `org/h2/util/AbbaLockingDetector.java:65`

### `Bits` — `org/h2/util/Bits.java:17`

- `Bits.uuidToBytes` — `org/h2/util/Bits.java:70`

### `ByteStack` — `org/h2/util/ByteStack.java:15`

- `ByteStack.isEmpty` — `org/h2/util/ByteStack.java:98`
- `ByteStack.peek` — `org/h2/util/ByteStack.java:85`
- `ByteStack.poll` — `org/h2/util/ByteStack.java:69`
- `ByteStack.pop` — `org/h2/util/ByteStack.java:53`
- `ByteStack.push` — `org/h2/util/ByteStack.java:36`
- `ByteStack.size` — `org/h2/util/ByteStack.java:107`

### `Cache` — `org/h2/util/Cache.java:13`

- `Cache.clear` — `org/h2/util/Cache.java:25`
- `Cache.find` — `org/h2/util/Cache.java:69`
- `Cache.get` — `org/h2/util/Cache.java:34`
- `Cache.getAllChanged` — `org/h2/util/Cache.java:20`
- `Cache.getMaxMemory` — `org/h2/util/Cache.java:83`
- `Cache.getMemory` — `org/h2/util/Cache.java:90`
- `Cache.put` — `org/h2/util/Cache.java:42`
- `Cache.remove` — `org/h2/util/Cache.java:60`
- `Cache.setMaxMemory` — `org/h2/util/Cache.java:76`
- `Cache.update` — `org/h2/util/Cache.java:52`

### `CacheHead` — `org/h2/util/CacheHead.java:11`

- `CacheHead.canRemove` — `org/h2/util/CacheHead.java:14`
- `CacheHead.getMemory` — `org/h2/util/CacheHead.java:19`

### `CacheLRU` — `org/h2/util/CacheLRU.java:18`

- `CacheLRU.clear` — `org/h2/util/CacheLRU.java:99`
- `CacheLRU.find` — `org/h2/util/CacheLRU.java:291`
- `CacheLRU.get` — `org/h2/util/CacheLRU.java:300`
- `CacheLRU.getAllChanged` — `org/h2/util/CacheLRU.java:341`
- `CacheLRU.getCache` — `org/h2/util/CacheLRU.java:77`
- `CacheLRU.getMaxMemory` — `org/h2/util/CacheLRU.java:366`
- `CacheLRU.getMemory` — `org/h2/util/CacheLRU.java:371`
- `CacheLRU.put` — `org/h2/util/CacheLRU.java:109`
- `CacheLRU.remove` — `org/h2/util/CacheLRU.java:258`
- `CacheLRU.setMaxMemory` — `org/h2/util/CacheLRU.java:357`
- `CacheLRU.update` — `org/h2/util/CacheLRU.java:127`

### `CacheObject` — `org/h2/util/CacheObject.java:13`

- `CacheObject.canRemove` — `org/h2/util/CacheObject.java:41`
- `CacheObject.compareTo` — `org/h2/util/CacheObject.java:76`
- `CacheObject.getMemory` — `org/h2/util/CacheObject.java:48`
- `CacheObject.getPos` — `org/h2/util/CacheObject.java:57`
- `CacheObject.isChanged` — `org/h2/util/CacheObject.java:67`
- `CacheObject.isStream` — `org/h2/util/CacheObject.java:80`
- `CacheObject.setChanged` — `org/h2/util/CacheObject.java:71`
- `CacheObject.setPos` — `org/h2/util/CacheObject.java:50`

### `CacheTQ` — `org/h2/util/CacheTQ.java:18`

- `CacheTQ.clear` — `org/h2/util/CacheTQ.java:38`
- `CacheTQ.find` — `org/h2/util/CacheTQ.java:46`
- `CacheTQ.get` — `org/h2/util/CacheTQ.java:55`
- `CacheTQ.getAllChanged` — `org/h2/util/CacheTQ.java:76`
- `CacheTQ.getMaxMemory` — `org/h2/util/CacheTQ.java:86`
- `CacheTQ.getMemory` — `org/h2/util/CacheTQ.java:91`
- `CacheTQ.put` — `org/h2/util/CacheTQ.java:96`
- `CacheTQ.remove` — `org/h2/util/CacheTQ.java:108`
- `CacheTQ.setMaxMemory` — `org/h2/util/CacheTQ.java:118`
- `CacheTQ.update` — `org/h2/util/CacheTQ.java:126`

### `CacheWriter` — `org/h2/util/CacheWriter.java:14`

- `CacheWriter.flushLog` — `org/h2/util/CacheWriter.java:29`
- `CacheWriter.getTrace` — `org/h2/util/CacheWriter.java:36`
- `CacheWriter.writeBack` — `org/h2/util/CacheWriter.java:21`

### `CloseWatcher` — `org/h2/util/CloseWatcher.java:21`

- `CloseWatcher.getCloseable` — `org/h2/util/CloseWatcher.java:113`
- `CloseWatcher.getOpenStackTrace` — `org/h2/util/CloseWatcher.java:109`
- `CloseWatcher.pollUnclosed` — `org/h2/util/CloseWatcher.java:57`
- `CloseWatcher.register` — `org/h2/util/CloseWatcher.java:82`
- `CloseWatcher.unregister` — `org/h2/util/CloseWatcher.java:99`

### `DateTimeTemplate` — `org/h2/util/DateTimeTemplate.java:46`

- `DateTimeTemplate.format` — `org/h2/util/DateTimeTemplate.java:178`
- `DateTimeTemplate.of` — `org/h2/util/DateTimeTemplate.java:430`
- `DateTimeTemplate.parse` — `org/h2/util/DateTimeTemplate.java:183`

### `DateTimeUtils` — `org/h2/util/DateTimeUtils.java:29`

- `DateTimeUtils.absoluteDayFromDateValue` — `org/h2/util/DateTimeUtils.java:873`
- `DateTimeUtils.absoluteDayFromYear` — `org/h2/util/DateTimeUtils.java:857`
- `DateTimeUtils.appendDate` — `org/h2/util/DateTimeUtils.java:981`
- `DateTimeUtils.appendTime` — `org/h2/util/DateTimeUtils.java:1003`
- `DateTimeUtils.appendTimeZone` — `org/h2/util/DateTimeUtils.java:1063`
- `DateTimeUtils.convertScale` — `org/h2/util/DateTimeUtils.java:1123`
- `DateTimeUtils.currentTimestamp` — `org/h2/util/DateTimeUtils.java:129`
- `DateTimeUtils.dateAndTimeFromValue` — `org/h2/util/DateTimeUtils.java:479`
- `DateTimeUtils.dateTimeToValue` — `org/h2/util/DateTimeUtils.java:517`
- `DateTimeUtils.dateValue` — `org/h2/util/DateTimeUtils.java:771`
- `DateTimeUtils.dateValueFromAbsoluteDay` — `org/h2/util/DateTimeUtils.java:902`
- `DateTimeUtils.dateValueFromDenormalizedDate` — `org/h2/util/DateTimeUtils.java:788`
- `DateTimeUtils.dateValueFromLocalSeconds` — `org/h2/util/DateTimeUtils.java:813`
- `DateTimeUtils.dayFromDateValue` — `org/h2/util/DateTimeUtils.java:759`
- `DateTimeUtils.decrementDateValue` — `org/h2/util/DateTimeUtils.java:959`
- `DateTimeUtils.getDayOfWeek` — `org/h2/util/DateTimeUtils.java:544`
- `DateTimeUtils.getDayOfWeekFromAbsolute` — `org/h2/util/DateTimeUtils.java:555`
- `DateTimeUtils.getDayOfYear` — `org/h2/util/DateTimeUtils.java:567`
- `DateTimeUtils.getDaysInMonth` — `org/h2/util/DateTimeUtils.java:710`
- `DateTimeUtils.getEpochSeconds` — `org/h2/util/DateTimeUtils.java:466`
- `DateTimeUtils.getIsoDayOfWeek` — `org/h2/util/DateTimeUtils.java:588`
- `DateTimeUtils.getIsoWeekOfYear` — `org/h2/util/DateTimeUtils.java:601`
- `DateTimeUtils.getIsoWeekYear` — `org/h2/util/DateTimeUtils.java:614`
- `DateTimeUtils.getSundayDayOfWeek` — `org/h2/util/DateTimeUtils.java:626`

### `DbDriverActivator` — `org/h2/util/DbDriverActivator.java:15`

- `DbDriverActivator.start` — `org/h2/util/DbDriverActivator.java:28`
- `DbDriverActivator.stop` — `org/h2/util/DbDriverActivator.java:48`

### `DebuggingThreadLocal` — `org/h2/util/DebuggingThreadLocal.java:17`

- `DebuggingThreadLocal.get` — `org/h2/util/DebuggingThreadLocal.java:32`
- `DebuggingThreadLocal.getSnapshotOfAllThreads` — `org/h2/util/DebuggingThreadLocal.java:41`
- `DebuggingThreadLocal.remove` — `org/h2/util/DebuggingThreadLocal.java:28`
- `DebuggingThreadLocal.set` — `org/h2/util/DebuggingThreadLocal.java:21`

### `HasSQL` — `org/h2/util/HasSQL.java:11`

- `HasSQL.getSQL` — `org/h2/util/HasSQL.java:61`
- `HasSQL.getTraceSQL` — `org/h2/util/HasSQL.java:49`

### `IOUtils` — `org/h2/util/IOUtils.java:34`

- `IOUtils.closeSilently` — `org/h2/util/IOUtils.java:45`
- `IOUtils.copy` — `org/h2/util/IOUtils.java:153`
- `IOUtils.copyAndClose` — `org/h2/util/IOUtils.java:111`
- `IOUtils.copyAndCloseInput` — `org/h2/util/IOUtils.java:133`
- `IOUtils.copyFiles` — `org/h2/util/IOUtils.java:460`
- `IOUtils.getAsciiReader` — `org/h2/util/IOUtils.java:421`
- `IOUtils.getBufferedWriter` — `org/h2/util/IOUtils.java:409`
- `IOUtils.getInputStreamFromString` — `org/h2/util/IOUtils.java:446`
- `IOUtils.getReader` — `org/h2/util/IOUtils.java:396`
- `IOUtils.nameSeparatorsToNative` — `org/h2/util/IOUtils.java:472`
- `IOUtils.readBytesAndClose` — `org/h2/util/IOUtils.java:288`
- `IOUtils.readFully` — `org/h2/util/IOUtils.java:340`
- `IOUtils.readStringAndClose` — `org/h2/util/IOUtils.java:314`
- `IOUtils.skipFully` — `org/h2/util/IOUtils.java:65`
- `IOUtils.trace` — `org/h2/util/IOUtils.java:432`

### `IntArray` — `org/h2/util/IntArray.java:13`

- `IntArray.add` — `org/h2/util/IntArray.java:50`
- `IntArray.ensureCapacity` — `org/h2/util/IntArray.java:89`
- `IntArray.equals` — `org/h2/util/IntArray.java:97`
- `IntArray.get` — `org/h2/util/IntArray.java:63`
- `IntArray.hashCode` — `org/h2/util/IntArray.java:114`
- `IntArray.remove` — `org/h2/util/IntArray.java:75`
- `IntArray.removeRange` — `org/h2/util/IntArray.java:162`
- `IntArray.size` — `org/h2/util/IntArray.java:131`
- `IntArray.toArray` — `org/h2/util/IntArray.java:140`
- `IntArray.toString` — `org/h2/util/IntArray.java:145`

### `IntervalUtils` — `org/h2/util/IntervalUtils.java:23`

- `IntervalUtils.appendInterval` — `org/h2/util/IntervalUtils.java:402`
- `IntervalUtils.daysFromInterval` — `org/h2/util/IntervalUtils.java:724`
- `IntervalUtils.hoursFromInterval` — `org/h2/util/IntervalUtils.java:753`
- `IntervalUtils.intervalFromAbsolute` — `org/h2/util/IntervalUtils.java:540`
- `IntervalUtils.intervalToAbsolute` — `org/h2/util/IntervalUtils.java:472`
- `IntervalUtils.minutesFromInterval` — `org/h2/util/IntervalUtils.java:792`
- `IntervalUtils.monthsFromInterval` — `org/h2/util/IntervalUtils.java:695`
- `IntervalUtils.nanosFromInterval` — `org/h2/util/IntervalUtils.java:834`
- `IntervalUtils.parseFormattedInterval` — `org/h2/util/IntervalUtils.java:62`
- `IntervalUtils.parseInterval` — `org/h2/util/IntervalUtils.java:220`
- `IntervalUtils.validateInterval` — `org/h2/util/IntervalUtils.java:603`
- `IntervalUtils.yearsFromInterval` — `org/h2/util/IntervalUtils.java:670`

### `JSR310Utils` — `org/h2/util/JSR310Utils.java:48`

- `JSR310Utils.durationToValue` — `org/h2/util/JSR310Utils.java:412`
- `JSR310Utils.instantToValue` — `org/h2/util/JSR310Utils.java:286`
- `JSR310Utils.localDateTimeToValue` — `org/h2/util/JSR310Utils.java:272`
- `JSR310Utils.localDateToValue` — `org/h2/util/JSR310Utils.java:249`
- `JSR310Utils.localTimeToValue` — `org/h2/util/JSR310Utils.java:261`
- `JSR310Utils.offsetDateTimeToValue` — `org/h2/util/JSR310Utils.java:306`
- `JSR310Utils.offsetTimeToValue` — `org/h2/util/JSR310Utils.java:338`
- `JSR310Utils.periodToValue` — `org/h2/util/JSR310Utils.java:361`
- `JSR310Utils.valueToDuration` — `org/h2/util/JSR310Utils.java:230`
- `JSR310Utils.valueToInstant` — `org/h2/util/JSR310Utils.java:128`
- `JSR310Utils.valueToLocalDate` — `org/h2/util/JSR310Utils.java:75`
- `JSR310Utils.valueToLocalDateTime` — `org/h2/util/JSR310Utils.java:112`
- `JSR310Utils.valueToLocalTime` — `org/h2/util/JSR310Utils.java:97`
- `JSR310Utils.valueToOffsetDateTime` — `org/h2/util/JSR310Utils.java:155`
- `JSR310Utils.valueToOffsetTime` — `org/h2/util/JSR310Utils.java:189`
- `JSR310Utils.valueToPeriod` — `org/h2/util/JSR310Utils.java:204`
- `JSR310Utils.valueToZonedDateTime` — `org/h2/util/JSR310Utils.java:172`
- `JSR310Utils.zonedDateTimeToValue` — `org/h2/util/JSR310Utils.java:322`

### `JdbcUtils` — `org/h2/util/JdbcUtils.java:55`

- `JdbcUtils.addClassFactory` — `org/h2/util/JdbcUtils.java:114`
- `JdbcUtils.closeSilently` — `org/h2/util/JdbcUtils.java:222`
- `JdbcUtils.deserialize` — `org/h2/util/JdbcUtils.java:408`
- `JdbcUtils.deserializeUuid` — `org/h2/util/JdbcUtils.java:459`
- `JdbcUtils.getConnection` — `org/h2/util/JdbcUtils.java:272`
- `JdbcUtils.getDriver` — `org/h2/util/JdbcUtils.java:349`
- `JdbcUtils.getMetaResultSet` — `org/h2/util/JdbcUtils.java:628`
- `JdbcUtils.isBuiltIn` — `org/h2/util/JdbcUtils.java:763`
- `JdbcUtils.load` — `org/h2/util/JdbcUtils.java:367`
- `JdbcUtils.loadUserClass` — `org/h2/util/JdbcUtils.java:148`
- `JdbcUtils.removeClassFactory` — `org/h2/util/JdbcUtils.java:123`
- `JdbcUtils.serialize` — `org/h2/util/JdbcUtils.java:382`
- `JdbcUtils.set` — `org/h2/util/JdbcUtils.java:475`
- `JdbcUtils.split` — `org/h2/util/JdbcUtils.java:773`

### `LegacyDateTimeUtils` — `org/h2/util/LegacyDateTimeUtils.java:31`

- `LegacyDateTimeUtils.dateValueFromLocalMillis` — `org/h2/util/LegacyDateTimeUtils.java:127`
- `LegacyDateTimeUtils.fromDate` — `org/h2/util/LegacyDateTimeUtils.java:58`
- `LegacyDateTimeUtils.fromTime` — `org/h2/util/LegacyDateTimeUtils.java:75`
- `LegacyDateTimeUtils.fromTimestamp` — `org/h2/util/LegacyDateTimeUtils.java:92`
- `LegacyDateTimeUtils.getMillis` — `org/h2/util/LegacyDateTimeUtils.java:230`
- `LegacyDateTimeUtils.getTimeZoneOffsetMillis` — `org/h2/util/LegacyDateTimeUtils.java:243`
- `LegacyDateTimeUtils.legacyClassToType` — `org/h2/util/LegacyDateTimeUtils.java:316`
- `LegacyDateTimeUtils.legacyObjectToValue` — `org/h2/util/LegacyDateTimeUtils.java:262`
- `LegacyDateTimeUtils.nanosFromLocalMillis` — `org/h2/util/LegacyDateTimeUtils.java:144`
- `LegacyDateTimeUtils.toDate` — `org/h2/util/LegacyDateTimeUtils.java:160`
- `LegacyDateTimeUtils.toTime` — `org/h2/util/LegacyDateTimeUtils.java:173`
- `LegacyDateTimeUtils.toTimestamp` — `org/h2/util/LegacyDateTimeUtils.java:194`
- `LegacyDateTimeUtils.valueToLegacyType` — `org/h2/util/LegacyDateTimeUtils.java:290`

### `MathUtils` — `org/h2/util/MathUtils.java:19`

- `MathUtils.convertIntToShort` — `org/h2/util/MathUtils.java:255`
- `MathUtils.convertLongToInt` — `org/h2/util/MathUtils.java:237`
- `MathUtils.generateAlternativeSeed` — `org/h2/util/MathUtils.java:130`
- `MathUtils.nextPowerOf2` — `org/h2/util/MathUtils.java:221`
- `MathUtils.randomBytes` — `org/h2/util/MathUtils.java:279`
- `MathUtils.randomInt` — `org/h2/util/MathUtils.java:305`
- `MathUtils.roundUpInt` — `org/h2/util/MathUtils.java:46`
- `MathUtils.roundUpLong` — `org/h2/util/MathUtils.java:60`
- `MathUtils.secureRandomBytes` — `org/h2/util/MathUtils.java:289`
- `MathUtils.secureRandomInt` — `org/h2/util/MathUtils.java:316`
- `MathUtils.secureRandomLong` — `org/h2/util/MathUtils.java:270`

### `MemoryEstimator` — `org/h2/util/MemoryEstimator.java:30`

- `MemoryEstimator.estimateMemory` — `org/h2/util/MemoryEstimator.java:61`
- `MemoryEstimator.samplingPct` — `org/h2/util/MemoryEstimator.java:144`

### `MemoryUnmapper` — `org/h2/util/MemoryUnmapper.java:19`

- `MemoryUnmapper.unmap` — `org/h2/util/MemoryUnmapper.java:65`

### `NetUtils` — `org/h2/util/NetUtils.java:25`

- `NetUtils.closeSilently` — `org/h2/util/NetUtils.java:243`
- `NetUtils.createLoopbackSocket` — `org/h2/util/NetUtils.java:45`
- `NetUtils.createServerSocket` — `org/h2/util/NetUtils.java:167`
- `NetUtils.createSocket` — `org/h2/util/NetUtils.java:70`
- `NetUtils.getHostName` — `org/h2/util/NetUtils.java:311`
- `NetUtils.getLocalAddress` — `org/h2/util/NetUtils.java:260`
- `NetUtils.ipToShortForm` — `org/h2/util/NetUtils.java:333`
- `NetUtils.isLocalAddress` — `org/h2/util/NetUtils.java:220`

### `NetworkConnectionInfo` — `org/h2/util/NetworkConnectionInfo.java:14`

- `NetworkConnectionInfo.getClient` — `org/h2/util/NetworkConnectionInfo.java:100`
- `NetworkConnectionInfo.getClientAddr` — `org/h2/util/NetworkConnectionInfo.java:73`
- `NetworkConnectionInfo.getClientInfo` — `org/h2/util/NetworkConnectionInfo.java:91`
- `NetworkConnectionInfo.getClientPort` — `org/h2/util/NetworkConnectionInfo.java:82`
- `NetworkConnectionInfo.getServer` — `org/h2/util/NetworkConnectionInfo.java:64`

### `OsgiDataSourceFactory` — `org/h2/util/OsgiDataSourceFactory.java:39`

- `OsgiDataSourceFactory.createConnectionPoolDataSource` — `org/h2/util/OsgiDataSourceFactory.java:85`
- `OsgiDataSourceFactory.createDataSource` — `org/h2/util/OsgiDataSourceFactory.java:55`
- `OsgiDataSourceFactory.createDriver` — `org/h2/util/OsgiDataSourceFactory.java:144`
- `OsgiDataSourceFactory.createXADataSource` — `org/h2/util/OsgiDataSourceFactory.java:115`

### `ParserUtil` — `org/h2/util/ParserUtil.java:9`

- `ParserUtil.getTokenType` — `org/h2/util/ParserUtil.java:678`
- `ParserUtil.isKeyword` — `org/h2/util/ParserUtil.java:620`
- `ParserUtil.isSimpleIdentifier` — `org/h2/util/ParserUtil.java:633`
- `ParserUtil.quoteIdentifier` — `org/h2/util/ParserUtil.java:602`

### `Permutations` — `org/h2/util/Permutations.java:32`

- `Permutations.create` — `org/h2/util/Permutations.java:66`
- `Permutations.next` — `org/h2/util/Permutations.java:162`

### `Profiler` — `org/h2/util/Profiler.java:32`

- `Profiler.getInstrumentation` — `org/h2/util/Profiler.java:116`
- `Profiler.getTop` — `org/h2/util/Profiler.java:445`
- `Profiler.main` — `org/h2/util/Profiler.java:127`
- `Profiler.premain` — `org/h2/util/Profiler.java:107`
- `Profiler.run` — `org/h2/util/Profiler.java:283`
- `Profiler.startCollecting` — `org/h2/util/Profiler.java:305`
- `Profiler.stopCollecting` — `org/h2/util/Profiler.java:317`

### `ScriptReader` — `org/h2/util/ScriptReader.java:20`

- `ScriptReader.close` — `org/h2/util/ScriptReader.java:80`
- `ScriptReader.isBlockRemark` — `org/h2/util/ScriptReader.java:323`
- `ScriptReader.isInsideRemark` — `org/h2/util/ScriptReader.java:313`
- `ScriptReader.readStatement` — `org/h2/util/ScriptReader.java:94`
- `ScriptReader.setSkipRemarks` — `org/h2/util/ScriptReader.java:332`

### `SimpleColumnInfo` — `org/h2/util/SimpleColumnInfo.java:16`

- `SimpleColumnInfo.equals` — `org/h2/util/SimpleColumnInfo.java:65`
- `SimpleColumnInfo.hashCode` — `org/h2/util/SimpleColumnInfo.java:77`

### `SmallLRUCache` — `org/h2/util/SmallLRUCache.java:17`

- `SmallLRUCache.newInstance` — `org/h2/util/SmallLRUCache.java:35`
- `SmallLRUCache.setMaxSize` — `org/h2/util/SmallLRUCache.java:39`

### `SmallMap` — `org/h2/util/SmallMap.java:17`

- `SmallMap.addObject` — `org/h2/util/SmallMap.java:42`
- `SmallMap.freeObject` — `org/h2/util/SmallMap.java:60`
- `SmallMap.getObject` — `org/h2/util/SmallMap.java:77`

### `SoftValuesHashMap` — `org/h2/util/SoftValuesHashMap.java:24`

- `SoftValuesHashMap.clear` — `org/h2/util/SoftValuesHashMap.java:85`
- `SoftValuesHashMap.entrySet` — `org/h2/util/SoftValuesHashMap.java:91`
- `SoftValuesHashMap.get` — `org/h2/util/SoftValuesHashMap.java:47`
- `SoftValuesHashMap.put` — `org/h2/util/SoftValuesHashMap.java:65`
- `SoftValuesHashMap.remove` — `org/h2/util/SoftValuesHashMap.java:78`

### `SortedProperties` — `org/h2/util/SortedProperties.java:31`

- `SortedProperties.fromLines` — `org/h2/util/SortedProperties.java:161`
- `SortedProperties.getBooleanProperty` — `org/h2/util/SortedProperties.java:53`
- `SortedProperties.getIntProperty` — `org/h2/util/SortedProperties.java:71`
- `SortedProperties.getStringProperty` — `org/h2/util/SortedProperties.java:89`
- `SortedProperties.keys` — `org/h2/util/SortedProperties.java:36`
- `SortedProperties.loadProperties` — `org/h2/util/SortedProperties.java:100`
- `SortedProperties.store` — `org/h2/util/SortedProperties.java:117`
- `SortedProperties.toLines` — `org/h2/util/SortedProperties.java:147`

### `SourceCompiler` — `org/h2/util/SourceCompiler.java:55`

- `SourceCompiler.call` — `org/h2/util/SourceCompiler.java:396`
- `SourceCompiler.findClass` — `org/h2/util/SourceCompiler.java:147`
- `SourceCompiler.getBytes` — `org/h2/util/SourceCompiler.java:558`
- `SourceCompiler.getCharContent` — `org/h2/util/SourceCompiler.java:540`
- `SourceCompiler.getClass` — `org/h2/util/SourceCompiler.java:130`
- `SourceCompiler.getClassLoader` — `org/h2/util/SourceCompiler.java:595`
- `SourceCompiler.getCompiledScript` — `org/h2/util/SourceCompiler.java:208`
- `SourceCompiler.getJavaFileForOutput` — `org/h2/util/SourceCompiler.java:600`
- `SourceCompiler.getMethod` — `org/h2/util/SourceCompiler.java:240`
- `SourceCompiler.isJavaxScriptSource` — `org/h2/util/SourceCompiler.java:197`
- `SourceCompiler.openOutputStream` — `org/h2/util/SourceCompiler.java:563`
- `SourceCompiler.parseClass` — `org/h2/util/SourceCompiler.java:508`
- `SourceCompiler.setJavaSystemCompiler` — `org/h2/util/SourceCompiler.java:119`
- `SourceCompiler.setSource` — `org/h2/util/SourceCompiler.java:109`

### `StringUtils` — `org/h2/util/StringUtils.java:28`

- `StringUtils.addAsterisk` — `org/h2/util/StringUtils.java:283`
- `StringUtils.appendHex` — `org/h2/util/StringUtils.java:1277`
- `StringUtils.appendToLength` — `org/h2/util/StringUtils.java:1360`
- `StringUtils.appendTwoDigits` — `org/h2/util/StringUtils.java:1327`
- `StringUtils.appendZeroPadded` — `org/h2/util/StringUtils.java:1342`
- `StringUtils.arrayCombine` — `org/h2/util/StringUtils.java:525`
- `StringUtils.arraySplit` — `org/h2/util/StringUtils.java:489`
- `StringUtils.cache` — `org/h2/util/StringUtils.java:1066`
- `StringUtils.clearCache` — `org/h2/util/StringUtils.java:1091`
- `StringUtils.cloneCharArray` — `org/h2/util/StringUtils.java:892`
- `StringUtils.convertBytesToHex` — `org/h2/util/StringUtils.java:1215`
- `StringUtils.convertHexToBytes` — `org/h2/util/StringUtils.java:1133`
- `StringUtils.convertHexWithSpacesToBytes` — `org/h2/util/StringUtils.java:1167`
- `StringUtils.decodeUnicodeStringSQL` — `org/h2/util/StringUtils.java:155`
- `StringUtils.escapeMetaDataPattern` — `org/h2/util/StringUtils.java:1379`
- `StringUtils.indent` — `org/h2/util/StringUtils.java:613`
- `StringUtils.isNullOrEmpty` — `org/h2/util/StringUtils.java:840`
- `StringUtils.isNumber` — `org/h2/util/StringUtils.java:1291`
- `StringUtils.isWhitespaceOrEmpty` — `org/h2/util/StringUtils.java:1311`
- `StringUtils.javaDecode` — `org/h2/util/StringUtils.java:303`
- `StringUtils.javaEncode` — `org/h2/util/StringUtils.java:200`
- `StringUtils.pad` — `org/h2/util/StringUtils.java:853`
- `StringUtils.parseUInt31` — `org/h2/util/StringUtils.java:1103`
- `StringUtils.quoteIdentifier` — `org/h2/util/StringUtils.java:782`

### `Task` — `org/h2/util/Task.java:14`

- `Task.call` — `org/h2/util/Task.java:39`
- `Task.execute` — `org/h2/util/Task.java:56`
- `Task.get` — `org/h2/util/Task.java:80`
- `Task.getException` — `org/h2/util/Task.java:102`
- `Task.isFinished` — `org/h2/util/Task.java:93`
- `Task.join` — `org/h2/util/Task.java:114`
- `Task.run` — `org/h2/util/Task.java:42`

### `TempFileDeleter` — `org/h2/util/TempFileDeleter.java:21`

- `TempFileDeleter.addFile` — `org/h2/util/TempFileDeleter.java:42`
- `TempFileDeleter.deleteAll` — `org/h2/util/TempFileDeleter.java:97`
- `TempFileDeleter.deleteFile` — `org/h2/util/TempFileDeleter.java:61`
- `TempFileDeleter.deleteUnused` — `org/h2/util/TempFileDeleter.java:107`
- `TempFileDeleter.getInstance` — `org/h2/util/TempFileDeleter.java:30`
- `TempFileDeleter.stopAutoDelete` — `org/h2/util/TempFileDeleter.java:121`

### `ThreadDeadlockDetector` — `org/h2/util/ThreadDeadlockDetector.java:27`

- `ThreadDeadlockDetector.dumpAllThreadsAndLocks` — `org/h2/util/ThreadDeadlockDetector.java:77`
- `ThreadDeadlockDetector.init` — `org/h2/util/ThreadDeadlockDetector.java:53`
- `ThreadDeadlockDetector.run` — `org/h2/util/ThreadDeadlockDetector.java:44`

### `TimeZoneProvider` — `org/h2/util/TimeZoneProvider.java:20`

- `TimeZoneProvider.equals` — `org/h2/util/TimeZoneProvider.java:258`
- `TimeZoneProvider.getDefault` — `org/h2/util/TimeZoneProvider.java:163`
- `TimeZoneProvider.getEpochSecondsFromLocal` — `org/h2/util/TimeZoneProvider.java:209`
- `TimeZoneProvider.getId` — `org/h2/util/TimeZoneProvider.java:216`
- `TimeZoneProvider.getShortId` — `org/h2/util/TimeZoneProvider.java:226`
- `TimeZoneProvider.getTimeZoneOffsetLocal` — `org/h2/util/TimeZoneProvider.java:198`
- `TimeZoneProvider.getTimeZoneOffsetUTC` — `org/h2/util/TimeZoneProvider.java:186`
- `TimeZoneProvider.hasFixedOffset` — `org/h2/util/TimeZoneProvider.java:235`
- `TimeZoneProvider.hashCode` — `org/h2/util/TimeZoneProvider.java:253`
- `TimeZoneProvider.ofId` — `org/h2/util/TimeZoneProvider.java:63`
- `TimeZoneProvider.ofOffset` — `org/h2/util/TimeZoneProvider.java:44`
- `TimeZoneProvider.toString` — `org/h2/util/TimeZoneProvider.java:303`

### `Tool` — `org/h2/util/Tool.java:22`

- `Tool.isOption` — `org/h2/util/Tool.java:139`
- `Tool.runTool` — `org/h2/util/Tool.java:46`
- `Tool.setOut` — `org/h2/util/Tool.java:36`

### `Utils` — `org/h2/util/Utils.java:33`

- `Utils.callMethod` — `org/h2/util/Utils.java:465`
- `Utils.callStaticMethod` — `org/h2/util/Utils.java:446`
- `Utils.cloneByteArray` — `org/h2/util/Utils.java:218`
- `Utils.collectGarbage` — `org/h2/util/Utils.java:289`
- `Utils.compareSecure` — `org/h2/util/Utils.java:118`
- `Utils.copy` — `org/h2/util/Utils.java:146`
- `Utils.copyBytes` — `org/h2/util/Utils.java:198`
- `Utils.createBackgroundThread` — `org/h2/util/Utils.java:765`
- `Utils.createSingleThreadExecutor` — `org/h2/util/Utils.java:756`
- `Utils.currentNanoTime` — `org/h2/util/Utils.java:714`
- `Utils.currentNanoTimePlusMillis` — `org/h2/util/Utils.java:731`
- `Utils.flushExecutor` — `org/h2/util/Utils.java:778`
- `Utils.getByteArrayHash` — `org/h2/util/Utils.java:89`
- `Utils.getGarbageCollectionCount` — `org/h2/util/Utils.java:272`
- `Utils.getGarbageCollectionTime` — `org/h2/util/Utils.java:261`
- `Utils.getMemoryFree` — `org/h2/util/Utils.java:247`
- `Utils.getMemoryMax` — `org/h2/util/Utils.java:257`
- `Utils.getMemoryUsed` — `org/h2/util/Utils.java:235`
- `Utils.getNonPrimitiveClass` — `org/h2/util/Utils.java:549`
- `Utils.getProperty` — `org/h2/util/Utils.java:634`
- `Utils.getResource` — `org/h2/util/Utils.java:389`
- `Utils.indexOf` — `org/h2/util/Utils.java:62`
- `Utils.isBackgroundThread` — `org/h2/util/Utils.java:800`
- `Utils.loadClass` — `org/h2/util/Utils.java:828`

### `Utils10` — `org/h2/util/Utils10.java:18`

- `Utils10.getTcpQuickack` — `org/h2/util/Utils10.java:31`
- `Utils10.setTcpQuickack` — `org/h2/util/Utils10.java:44`

### `Utils21` — `org/h2/util/Utils21.java:14`

- `Utils21.newVirtualThread` — `org/h2/util/Utils21.java:31`

## org.h2.util.geometry

### `EWKBUtils` — `org/h2/util/geometry/EWKBUtils.java:46`

- `EWKBUtils.envelope2wkb` — `org/h2/util/geometry/EWKBUtils.java:525`
- `EWKBUtils.ewkb2ewkb` — `org/h2/util/geometry/EWKBUtils.java:271`
- `EWKBUtils.getDimensionSystem` — `org/h2/util/geometry/EWKBUtils.java:502`
- `EWKBUtils.parseEWKB` — `org/h2/util/geometry/EWKBUtils.java:301`
- `EWKBUtils.toString` — `org/h2/util/geometry/EWKBUtils.java:238`
- `EWKBUtils.type2dimensionSystem` — `org/h2/util/geometry/EWKBUtils.java:316`

### `EWKTUtils` — `org/h2/util/geometry/EWKTUtils.java:41`

- `EWKTUtils.ewkb2ewkt` — `org/h2/util/geometry/EWKTUtils.java:523`
- `EWKTUtils.ewkt2ewkb` — `org/h2/util/geometry/EWKTUtils.java:549`
- `EWKTUtils.formatGeometryTypeAndDimensionSystem` — `org/h2/util/geometry/EWKTUtils.java:636`
- `EWKTUtils.getDimensionSystem` — `org/h2/util/geometry/EWKTUtils.java:878`
- `EWKTUtils.hasCoordinate` — `org/h2/util/geometry/EWKTUtils.java:398`
- `EWKTUtils.hasMoreCoordinates` — `org/h2/util/geometry/EWKTUtils.java:459`
- `EWKTUtils.parseDimensionSystem` — `org/h2/util/geometry/EWKTUtils.java:616`
- `EWKTUtils.parseEWKT` — `org/h2/util/geometry/EWKTUtils.java:577`
- `EWKTUtils.parseGeometryType` — `org/h2/util/geometry/EWKTUtils.java:591`
- `EWKTUtils.readCoordinate` — `org/h2/util/geometry/EWKTUtils.java:406`
- `EWKTUtils.toString` — `org/h2/util/geometry/EWKTUtils.java:509`

### `GeoJsonUtils` — `org/h2/util/geometry/GeoJsonUtils.java:43`

- `GeoJsonUtils.ewkbToGeoJson` — `org/h2/util/geometry/GeoJsonUtils.java:225`
- `GeoJsonUtils.geoJsonToEwkb` — `org/h2/util/geometry/GeoJsonUtils.java:243`

### `GeometryUtils` — `org/h2/util/geometry/GeometryUtils.java:11`

- `GeometryUtils.getDimensionSystem` — `org/h2/util/geometry/GeometryUtils.java:278`
- `GeometryUtils.getEnvelope` — `org/h2/util/geometry/GeometryUtils.java:231`
- `GeometryUtils.intersects` — `org/h2/util/geometry/GeometryUtils.java:405`
- `GeometryUtils.union` — `org/h2/util/geometry/GeometryUtils.java:423`

### `JTSUtils` — `org/h2/util/geometry/JTSUtils.java:49`

- `JTSUtils.ewkb2geometry` — `org/h2/util/geometry/JTSUtils.java:237`
- `JTSUtils.geometry2ewkb` — `org/h2/util/geometry/JTSUtils.java:263`
- `JTSUtils.getDimensionSystem` — `org/h2/util/geometry/JTSUtils.java:436`
- `JTSUtils.parseGeometry` — `org/h2/util/geometry/JTSUtils.java:292`

## org.h2.util.json

### `JSONArray` — `org/h2/util/json/JSONArray.java:15`

- `JSONArray.addTo` — `org/h2/util/json/JSONArray.java:33`
- `JSONArray.getArray` — `org/h2/util/json/JSONArray.java:55`
- `JSONArray.getElement` — `org/h2/util/json/JSONArray.java:87`
- `JSONArray.length` — `org/h2/util/json/JSONArray.java:46`

### `JSONBoolean` — `org/h2/util/json/JSONBoolean.java:11`

- `JSONBoolean.addTo` — `org/h2/util/json/JSONBoolean.java:30`
- `JSONBoolean.getBoolean` — `org/h2/util/json/JSONBoolean.java:43`

### `JSONByteArrayTarget` — `org/h2/util/json/JSONByteArrayTarget.java:23`

- `JSONByteArrayTarget.encodeString` — `org/h2/util/json/JSONByteArrayTarget.java:46`
- `JSONByteArrayTarget.endArray` — `org/h2/util/json/JSONByteArrayTarget.java:156`
- `JSONByteArrayTarget.endObject` — `org/h2/util/json/JSONByteArrayTarget.java:139`
- `JSONByteArrayTarget.getResult` — `org/h2/util/json/JSONByteArrayTarget.java:246`
- `JSONByteArrayTarget.isPropertyExpected` — `org/h2/util/json/JSONByteArrayTarget.java:236`
- `JSONByteArrayTarget.isValueSeparatorExpected` — `org/h2/util/json/JSONByteArrayTarget.java:241`
- `JSONByteArrayTarget.member` — `org/h2/util/json/JSONByteArrayTarget.java:165`
- `JSONByteArrayTarget.startArray` — `org/h2/util/json/JSONByteArrayTarget.java:148`
- `JSONByteArrayTarget.startObject` — `org/h2/util/json/JSONByteArrayTarget.java:131`
- `JSONByteArrayTarget.valueFalse` — `org/h2/util/json/JSONByteArrayTarget.java:182`
- `JSONByteArrayTarget.valueNull` — `org/h2/util/json/JSONByteArrayTarget.java:175`
- `JSONByteArrayTarget.valueNumber` — `org/h2/util/json/JSONByteArrayTarget.java:196`
- `JSONByteArrayTarget.valueString` — `org/h2/util/json/JSONByteArrayTarget.java:211`
- `JSONByteArrayTarget.valueTrue` — `org/h2/util/json/JSONByteArrayTarget.java:189`

### `JSONBytesSource` — `org/h2/util/json/JSONBytesSource.java:15`

- `JSONBytesSource.normalize` — `org/h2/util/json/JSONBytesSource.java:91`
- `JSONBytesSource.parse` — `org/h2/util/json/JSONBytesSource.java:28`
- `JSONBytesSource.toString` — `org/h2/util/json/JSONBytesSource.java:253`

### `JSONItemType` — `org/h2/util/json/JSONItemType.java:11`

- `JSONItemType.includes` — `org/h2/util/json/JSONItemType.java:41`

### `JSONNull` — `org/h2/util/json/JSONNull.java:11`

- `JSONNull.addTo` — `org/h2/util/json/JSONNull.java:22`

### `JSONNumber` — `org/h2/util/json/JSONNumber.java:13`

- `JSONNumber.addTo` — `org/h2/util/json/JSONNumber.java:22`
- `JSONNumber.getBigDecimal` — `org/h2/util/json/JSONNumber.java:31`

### `JSONObject` — `org/h2/util/json/JSONObject.java:15`

- `JSONObject.addTo` — `org/h2/util/json/JSONObject.java:33`
- `JSONObject.getFirst` — `org/h2/util/json/JSONObject.java:60`
- `JSONObject.getMembers` — `org/h2/util/json/JSONObject.java:48`

### `JSONString` — `org/h2/util/json/JSONString.java:11`

- `JSONString.addTo` — `org/h2/util/json/JSONString.java:20`
- `JSONString.getString` — `org/h2/util/json/JSONString.java:29`

### `JSONStringSource` — `org/h2/util/json/JSONStringSource.java:15`

- `JSONStringSource.normalize` — `org/h2/util/json/JSONStringSource.java:40`
- `JSONStringSource.parse` — `org/h2/util/json/JSONStringSource.java:28`
- `JSONStringSource.toString` — `org/h2/util/json/JSONStringSource.java:157`

### `JSONStringTarget` — `org/h2/util/json/JSONStringTarget.java:15`

- `JSONStringTarget.encodeString` — `org/h2/util/json/JSONStringTarget.java:44`
- `JSONStringTarget.endArray` — `org/h2/util/json/JSONStringTarget.java:152`
- `JSONStringTarget.endObject` — `org/h2/util/json/JSONStringTarget.java:135`
- `JSONStringTarget.getResult` — `org/h2/util/json/JSONStringTarget.java:240`
- `JSONStringTarget.isPropertyExpected` — `org/h2/util/json/JSONStringTarget.java:230`
- `JSONStringTarget.isValueSeparatorExpected` — `org/h2/util/json/JSONStringTarget.java:235`
- `JSONStringTarget.member` — `org/h2/util/json/JSONStringTarget.java:161`
- `JSONStringTarget.startArray` — `org/h2/util/json/JSONStringTarget.java:144`
- `JSONStringTarget.startObject` — `org/h2/util/json/JSONStringTarget.java:127`
- `JSONStringTarget.valueFalse` — `org/h2/util/json/JSONStringTarget.java:178`
- `JSONStringTarget.valueNull` — `org/h2/util/json/JSONStringTarget.java:171`
- `JSONStringTarget.valueNumber` — `org/h2/util/json/JSONStringTarget.java:192`
- `JSONStringTarget.valueString` — `org/h2/util/json/JSONStringTarget.java:205`
- `JSONStringTarget.valueTrue` — `org/h2/util/json/JSONStringTarget.java:185`

### `JSONTarget` — `org/h2/util/json/JSONTarget.java:16`

- `JSONTarget.endArray` — `org/h2/util/json/JSONTarget.java:36`
- `JSONTarget.endObject` — `org/h2/util/json/JSONTarget.java:26`
- `JSONTarget.getResult` — `org/h2/util/json/JSONTarget.java:103`
- `JSONTarget.isPropertyExpected` — `org/h2/util/json/JSONTarget.java:89`
- `JSONTarget.isValueSeparatorExpected` — `org/h2/util/json/JSONTarget.java:96`
- `JSONTarget.member` — `org/h2/util/json/JSONTarget.java:44`
- `JSONTarget.startArray` — `org/h2/util/json/JSONTarget.java:31`
- `JSONTarget.startObject` — `org/h2/util/json/JSONTarget.java:21`
- `JSONTarget.valueFalse` — `org/h2/util/json/JSONTarget.java:58`
- `JSONTarget.valueNull` — `org/h2/util/json/JSONTarget.java:51`
- `JSONTarget.valueNumber` — `org/h2/util/json/JSONTarget.java:73`
- `JSONTarget.valueString` — `org/h2/util/json/JSONTarget.java:81`
- `JSONTarget.valueTrue` — `org/h2/util/json/JSONTarget.java:65`

### `JSONTextSource` — `org/h2/util/json/JSONTextSource.java:11`


### `JSONValidationTarget` — `org/h2/util/json/JSONValidationTarget.java:11`

- `JSONValidationTarget.getResult` — `org/h2/util/json/JSONValidationTarget.java:18`

### `JSONValidationTargetWithUniqueKeys` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:17`

- `JSONValidationTargetWithUniqueKeys.endArray` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:66`
- `JSONValidationTargetWithUniqueKeys.endObject` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:46`
- `JSONValidationTargetWithUniqueKeys.getResult` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:150`
- `JSONValidationTargetWithUniqueKeys.isPropertyExpected` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:140`
- `JSONValidationTargetWithUniqueKeys.isValueSeparatorExpected` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:145`
- `JSONValidationTargetWithUniqueKeys.member` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:75`
- `JSONValidationTargetWithUniqueKeys.startArray` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:58`
- `JSONValidationTargetWithUniqueKeys.startObject` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:38`
- `JSONValidationTargetWithUniqueKeys.valueFalse` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:90`
- `JSONValidationTargetWithUniqueKeys.valueNull` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:84`
- `JSONValidationTargetWithUniqueKeys.valueNumber` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:102`
- `JSONValidationTargetWithUniqueKeys.valueString` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:108`
- `JSONValidationTargetWithUniqueKeys.valueTrue` — `org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:96`

### `JSONValidationTargetWithoutUniqueKeys` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:15`

- `JSONValidationTargetWithoutUniqueKeys.endArray` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:59`
- `JSONValidationTargetWithoutUniqueKeys.endObject` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:44`
- `JSONValidationTargetWithoutUniqueKeys.getResult` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:136`
- `JSONValidationTargetWithoutUniqueKeys.isPropertyExpected` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:126`
- `JSONValidationTargetWithoutUniqueKeys.isValueSeparatorExpected` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:131`
- `JSONValidationTargetWithoutUniqueKeys.member` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:67`
- `JSONValidationTargetWithoutUniqueKeys.startArray` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:52`
- `JSONValidationTargetWithoutUniqueKeys.startObject` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:37`
- `JSONValidationTargetWithoutUniqueKeys.valueFalse` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:82`
- `JSONValidationTargetWithoutUniqueKeys.valueNull` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:76`
- `JSONValidationTargetWithoutUniqueKeys.valueNumber` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:94`
- `JSONValidationTargetWithoutUniqueKeys.valueString` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:100`
- `JSONValidationTargetWithoutUniqueKeys.valueTrue` — `org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:88`

### `JSONValue` — `org/h2/util/json/JSONValue.java:11`

- `JSONValue.addTo` — `org/h2/util/json/JSONValue.java:22`
- `JSONValue.toString` — `org/h2/util/json/JSONValue.java:25`

### `JSONValueTarget` — `org/h2/util/json/JSONValueTarget.java:14`

- `JSONValueTarget.endArray` — `org/h2/util/json/JSONValueTarget.java:64`
- `JSONValueTarget.endObject` — `org/h2/util/json/JSONValueTarget.java:43`
- `JSONValueTarget.getResult` — `org/h2/util/json/JSONValueTarget.java:148`
- `JSONValueTarget.isPropertyExpected` — `org/h2/util/json/JSONValueTarget.java:138`
- `JSONValueTarget.isValueSeparatorExpected` — `org/h2/util/json/JSONValueTarget.java:143`
- `JSONValueTarget.member` — `org/h2/util/json/JSONValueTarget.java:74`
- `JSONValueTarget.startArray` — `org/h2/util/json/JSONValueTarget.java:56`
- `JSONValueTarget.startObject` — `org/h2/util/json/JSONValueTarget.java:35`
- `JSONValueTarget.valueFalse` — `org/h2/util/json/JSONValueTarget.java:89`
- `JSONValueTarget.valueNull` — `org/h2/util/json/JSONValueTarget.java:83`
- `JSONValueTarget.valueNumber` — `org/h2/util/json/JSONValueTarget.java:101`
- `JSONValueTarget.valueString` — `org/h2/util/json/JSONValueTarget.java:107`
- `JSONValueTarget.valueTrue` — `org/h2/util/json/JSONValueTarget.java:95`

### `JsonConstructorUtils` — `org/h2/util/json/JsonConstructorUtils.java:19`

- `JsonConstructorUtils.jsonArrayAppend` — `org/h2/util/json/JsonConstructorUtils.java:91`
- `JsonConstructorUtils.jsonObjectAppend` — `org/h2/util/json/JsonConstructorUtils.java:44`
- `JsonConstructorUtils.jsonObjectFinish` — `org/h2/util/json/JsonConstructorUtils.java:66`

## org.h2.value

### `CaseInsensitiveConcurrentMap` — `org/h2/value/CaseInsensitiveConcurrentMap.java:17`

- `CaseInsensitiveConcurrentMap.containsKey` — `org/h2/value/CaseInsensitiveConcurrentMap.java:37`
- `CaseInsensitiveConcurrentMap.get` — `org/h2/value/CaseInsensitiveConcurrentMap.java:22`
- `CaseInsensitiveConcurrentMap.put` — `org/h2/value/CaseInsensitiveConcurrentMap.java:27`
- `CaseInsensitiveConcurrentMap.putIfAbsent` — `org/h2/value/CaseInsensitiveConcurrentMap.java:32`
- `CaseInsensitiveConcurrentMap.remove` — `org/h2/value/CaseInsensitiveConcurrentMap.java:42`

### `CaseInsensitiveMap` — `org/h2/value/CaseInsensitiveMap.java:16`

- `CaseInsensitiveMap.containsKey` — `org/h2/value/CaseInsensitiveMap.java:52`
- `CaseInsensitiveMap.get` — `org/h2/value/CaseInsensitiveMap.java:37`
- `CaseInsensitiveMap.put` — `org/h2/value/CaseInsensitiveMap.java:42`
- `CaseInsensitiveMap.putIfAbsent` — `org/h2/value/CaseInsensitiveMap.java:47`
- `CaseInsensitiveMap.remove` — `org/h2/value/CaseInsensitiveMap.java:57`

### `CharsetCollator` — `org/h2/value/CharsetCollator.java:17`

- `CharsetCollator.compare` — `org/h2/value/CharsetCollator.java:30`
- `CharsetCollator.compareTo` — `org/h2/value/CharsetCollator.java:68`
- `CharsetCollator.getCharset` — `org/h2/value/CharsetCollator.java:25`
- `CharsetCollator.getCollationKey` — `org/h2/value/CharsetCollator.java:49`
- `CharsetCollator.hashCode` — `org/h2/value/CharsetCollator.java:54`
- `CharsetCollator.toByteArray` — `org/h2/value/CharsetCollator.java:73`

### `CompareMode` — `org/h2/value/CompareMode.java:19`

- `CompareMode.compareString` — `org/h2/value/CompareMode.java:160`
- `CompareMode.equals` — `org/h2/value/CompareMode.java:253`
- `CompareMode.equalsChars` — `org/h2/value/CompareMode.java:136`
- `CompareMode.getCollationLocales` — `org/h2/value/CompareMode.java:118`
- `CompareMode.getCollator` — `org/h2/value/CompareMode.java:201`
- `CompareMode.getInstance` — `org/h2/value/CompareMode.java:80`
- `CompareMode.getName` — `org/h2/value/CompareMode.java:173`
- `CompareMode.getStrength` — `org/h2/value/CompareMode.java:248`
- `CompareMode.hashCode` — `org/h2/value/CompareMode.java:270`

### `CompareModeDefault` — `org/h2/value/CompareModeDefault.java:18`

- `CompareModeDefault.compareString` — `org/h2/value/CompareModeDefault.java:41`
- `CompareModeDefault.equalsChars` — `org/h2/value/CompareModeDefault.java:61`

### `CompareModeIcu4J` — `org/h2/value/CompareModeIcu4J.java:20`

- `CompareModeIcu4J.compareString` — `org/h2/value/CompareModeIcu4J.java:32`
- `CompareModeIcu4J.equalsChars` — `org/h2/value/CompareModeIcu4J.java:44`

### `DataType` — `org/h2/value/DataType.java:28`

- `DataType.addPrecision` — `org/h2/value/DataType.java:791`
- `DataType.areStableComparable` — `org/h2/value/DataType.java:592`
- `DataType.convertSQLTypeToValueType` — `org/h2/value/DataType.java:366`
- `DataType.convertTypeToSQLType` — `org/h2/value/DataType.java:343`
- `DataType.createDate` — `org/h2/value/DataType.java:267`
- `DataType.createNumeric` — `org/h2/value/DataType.java:249`
- `DataType.getDataType` — `org/h2/value/DataType.java:327`
- `DataType.getDefaultForPrimitiveType` — `org/h2/value/DataType.java:806`
- `DataType.getTypeByName` — `org/h2/value/DataType.java:545`
- `DataType.getValueTypeFromResultSet` — `org/h2/value/DataType.java:392`
- `DataType.hasTotalOrdering` — `org/h2/value/DataType.java:741`
- `DataType.isBinaryColumn` — `org/h2/value/DataType.java:411`
- `DataType.isBinaryStringOrSpecialBinaryType` — `org/h2/value/DataType.java:720`
- `DataType.isBinaryStringType` — `org/h2/value/DataType.java:687`
- `DataType.isCharacterStringType` — `org/h2/value/DataType.java:697`
- `DataType.isDateTimeType` — `org/h2/value/DataType.java:637`
- `DataType.isIndexable` — `org/h2/value/DataType.java:559`
- `DataType.isIntervalType` — `org/h2/value/DataType.java:647`
- `DataType.isLargeObject` — `org/h2/value/DataType.java:667`
- `DataType.isNumericType` — `org/h2/value/DataType.java:677`
- `DataType.isStringType` — `org/h2/value/DataType.java:707`
- `DataType.isYearMonthIntervalType` — `org/h2/value/DataType.java:657`
- `DataType.sqlTypeToString` — `org/h2/value/DataType.java:519`

### `ExtTypeInfo` — `org/h2/value/ExtTypeInfo.java:13`

- `ExtTypeInfo.toString` — `org/h2/value/ExtTypeInfo.java:16`

### `ExtTypeInfoEnum` — `org/h2/value/ExtTypeInfoEnum.java:19`

- `ExtTypeInfoEnum.equals` — `org/h2/value/ExtTypeInfoEnum.java:199`
- `ExtTypeInfoEnum.getCount` — `org/h2/value/ExtTypeInfoEnum.java:129`
- `ExtTypeInfoEnum.getEnumerator` — `org/h2/value/ExtTypeInfoEnum.java:140`
- `ExtTypeInfoEnum.getEnumeratorsForBinaryOperation` — `org/h2/value/ExtTypeInfoEnum.java:35`
- `ExtTypeInfoEnum.getSQL` — `org/h2/value/ExtTypeInfoEnum.java:210`
- `ExtTypeInfoEnum.getValue` — `org/h2/value/ExtTypeInfoEnum.java:150`
- `ExtTypeInfoEnum.hashCode` — `org/h2/value/ExtTypeInfoEnum.java:194`

### `ExtTypeInfoGeometry` — `org/h2/value/ExtTypeInfoGeometry.java:15`

- `ExtTypeInfoGeometry.equals` — `org/h2/value/ExtTypeInfoGeometry.java:57`
- `ExtTypeInfoGeometry.getSQL` — `org/h2/value/ExtTypeInfoGeometry.java:69`
- `ExtTypeInfoGeometry.getSrid` — `org/h2/value/ExtTypeInfoGeometry.java:88`
- `ExtTypeInfoGeometry.getType` — `org/h2/value/ExtTypeInfoGeometry.java:79`
- `ExtTypeInfoGeometry.hashCode` — `org/h2/value/ExtTypeInfoGeometry.java:52`

### `ExtTypeInfoNumeric` — `org/h2/value/ExtTypeInfoNumeric.java:11`

- `ExtTypeInfoNumeric.getSQL` — `org/h2/value/ExtTypeInfoNumeric.java:22`

### `ExtTypeInfoRow` — `org/h2/value/ExtTypeInfoRow.java:21`

- `ExtTypeInfoRow.equals` — `org/h2/value/ExtTypeInfoRow.java:108`
- `ExtTypeInfoRow.getFields` — `org/h2/value/ExtTypeInfoRow.java:75`
- `ExtTypeInfoRow.getSQL` — `org/h2/value/ExtTypeInfoRow.java:80`
- `ExtTypeInfoRow.hashCode` — `org/h2/value/ExtTypeInfoRow.java:95`

### `Transfer` — `org/h2/value/Transfer.java:49`

- `Transfer.close` — `org/h2/value/Transfer.java:478`
- `Transfer.flush` — `org/h2/value/Transfer.java:216`
- `Transfer.getSocket` — `org/h2/value/Transfer.java:1289`
- `Transfer.getVersion` — `org/h2/value/Transfer.java:1330`
- `Transfer.init` — `org/h2/value/Transfer.java:196`
- `Transfer.isClosed` — `org/h2/value/Transfer.java:1334`
- `Transfer.openNewConnection` — `org/h2/value/Transfer.java:1317`
- `Transfer.readBoolean` — `org/h2/value/Transfer.java:238`
- `Transfer.readByte` — `org/h2/value/Transfer.java:260`
- `Transfer.readBytes` — `org/h2/value/Transfer.java:449`
- `Transfer.readInt` — `org/h2/value/Transfer.java:304`
- `Transfer.readLong` — `org/h2/value/Transfer.java:326`
- `Transfer.readRowCount` — `org/h2/value/Transfer.java:1268`
- `Transfer.readString` — `org/h2/value/Transfer.java:396`
- `Transfer.readTypeInfo` — `org/h2/value/Transfer.java:666`
- `Transfer.readValue` — `org/h2/value/Transfer.java:1090`
- `Transfer.setSSL` — `org/h2/value/Transfer.java:1307`
- `Transfer.setSession` — `org/h2/value/Transfer.java:1298`
- `Transfer.setVersion` — `org/h2/value/Transfer.java:1326`
- `Transfer.verifyLobMac` — `org/h2/value/Transfer.java:1350`
- `Transfer.writeBoolean` — `org/h2/value/Transfer.java:227`
- `Transfer.writeByte` — `org/h2/value/Transfer.java:249`
- `Transfer.writeBytes` — `org/h2/value/Transfer.java:419`
- `Transfer.writeInt` — `org/h2/value/Transfer.java:293`

### `TypeInfo` — `org/h2/value/TypeInfo.java:23`

- `TypeInfo.areComparable` — `org/h2/value/TypeInfo.java:779`
- `TypeInfo.areSameTypes` — `org/h2/value/TypeInfo.java:738`
- `TypeInfo.checkComparable` — `org/h2/value/TypeInfo.java:764`
- `TypeInfo.equals` — `org/h2/value/TypeInfo.java:1397`
- `TypeInfo.getDecimalPrecision` — `org/h2/value/TypeInfo.java:1490`
- `TypeInfo.getDeclaredPrecision` — `org/h2/value/TypeInfo.java:1095`
- `TypeInfo.getDeclaredScale` — `org/h2/value/TypeInfo.java:1166`
- `TypeInfo.getDeclaredTypeName` — `org/h2/value/TypeInfo.java:1516`
- `TypeInfo.getDisplaySize` — `org/h2/value/TypeInfo.java:1175`
- `TypeInfo.getExtTypeInfo` — `org/h2/value/TypeInfo.java:1265`
- `TypeInfo.getHigherType` — `org/h2/value/TypeInfo.java:514`
- `TypeInfo.getPrecision` — `org/h2/value/TypeInfo.java:1007`
- `TypeInfo.getSQL` — `org/h2/value/TypeInfo.java:1270`
- `TypeInfo.getScale` — `org/h2/value/TypeInfo.java:1104`
- `TypeInfo.getType` — `org/h2/value/TypeInfo.java:989`
- `TypeInfo.getTypeInfo` — `org/h2/value/TypeInfo.java:286`
- `TypeInfo.getValueType` — `org/h2/value/TypeInfo.java:998`
- `TypeInfo.hashCode` — `org/h2/value/TypeInfo.java:1387`
- `TypeInfo.haveSameOrdering` — `org/h2/value/TypeInfo.java:871`
- `TypeInfo.toDecfloatType` — `org/h2/value/TypeInfo.java:1445`
- `TypeInfo.toNumericType` — `org/h2/value/TypeInfo.java:1414`
- `TypeInfo.unwrapRow` — `org/h2/value/TypeInfo.java:1474`

### `Typed` — `org/h2/value/Typed.java:11`

- `Typed.getType` — `org/h2/value/Typed.java:18`

### `Value` — `org/h2/value/Value.java:53`

- `Value.add` — `org/h2/value/Value.java:929`
- `Value.castTo` — `org/h2/value/Value.java:1105`
- `Value.charLength` — `org/h2/value/Value.java:2832`
- `Value.clearCache` — `org/h2/value/Value.java:773`
- `Value.compareTo` — `org/h2/value/Value.java:2643`
- `Value.compareTypeSafe` — `org/h2/value/Value.java:2631`
- `Value.compareWithNull` — `org/h2/value/Value.java:2717`
- `Value.containsNull` — `org/h2/value/Value.java:2730`
- `Value.convertForAssignTo` — `org/h2/value/Value.java:1122`
- `Value.convertTo` — `org/h2/value/Value.java:995`
- `Value.convertToAnyArray` — `org/h2/value/Value.java:1076`
- `Value.convertToAnyJson` — `org/h2/value/Value.java:1065`
- `Value.convertToAnyRow` — `org/h2/value/Value.java:1088`
- `Value.convertToBigint` — `org/h2/value/Value.java:1651`
- `Value.convertToBoolean` — `org/h2/value/Value.java:1448`
- `Value.convertToChar` — `org/h2/value/Value.java:1226`
- `Value.convertToDate` — `org/h2/value/Value.java:1867`
- `Value.convertToDouble` — `org/h2/value/Value.java:1763`
- `Value.convertToEnum` — `org/h2/value/Value.java:2306`
- `Value.convertToGeometry` — `org/h2/value/Value.java:2341`
- `Value.convertToInt` — `org/h2/value/Value.java:1595`
- `Value.convertToJavaObject` — `org/h2/value/Value.java:2275`
- `Value.convertToJson` — `org/h2/value/Value.java:2405`
- `Value.convertToLong` — `org/h2/value/Value.java:2797`

### `ValueArray` — `org/h2/value/ValueArray.java:15`

- `ValueArray.compareTypeSafe` — `org/h2/value/ValueArray.java:96`
- `ValueArray.equals` — `org/h2/value/ValueArray.java:129`
- `ValueArray.get` — `org/h2/value/ValueArray.java:47`
- `ValueArray.getComponentType` — `org/h2/value/ValueArray.java:79`
- `ValueArray.getSQL` — `org/h2/value/ValueArray.java:116`
- `ValueArray.getString` — `org/h2/value/ValueArray.java:84`
- `ValueArray.getType` — `org/h2/value/ValueArray.java:65`
- `ValueArray.getValueType` — `org/h2/value/ValueArray.java:75`

### `ValueBigint` — `org/h2/value/ValueBigint.java:20`

- `ValueBigint.add` — `org/h2/value/ValueBigint.java:70`
- `ValueBigint.compareTypeSafe` — `org/h2/value/ValueBigint.java:206`
- `ValueBigint.divide` — `org/h2/value/ValueBigint.java:134`
- `ValueBigint.equals` — `org/h2/value/ValueBigint.java:234`
- `ValueBigint.get` — `org/h2/value/ValueBigint.java:226`
- `ValueBigint.getBigDecimal` — `org/h2/value/ValueBigint.java:191`
- `ValueBigint.getBigInteger` — `org/h2/value/ValueBigint.java:186`
- `ValueBigint.getBytes` — `org/h2/value/ValueBigint.java:174`
- `ValueBigint.getDouble` — `org/h2/value/ValueBigint.java:201`
- `ValueBigint.getFloat` — `org/h2/value/ValueBigint.java:196`
- `ValueBigint.getLong` — `org/h2/value/ValueBigint.java:181`
- `ValueBigint.getSQL` — `org/h2/value/ValueBigint.java:156`
- `ValueBigint.getSignum` — `org/h2/value/ValueBigint.java:85`
- `ValueBigint.getString` — `org/h2/value/ValueBigint.java:211`
- `ValueBigint.getType` — `org/h2/value/ValueBigint.java:164`
- `ValueBigint.getValueType` — `org/h2/value/ValueBigint.java:169`
- `ValueBigint.hashCode` — `org/h2/value/ValueBigint.java:216`
- `ValueBigint.modulus` — `org/h2/value/ValueBigint.java:147`
- `ValueBigint.multiply` — `org/h2/value/ValueBigint.java:118`
- `ValueBigint.negate` — `org/h2/value/ValueBigint.java:90`
- `ValueBigint.subtract` — `org/h2/value/ValueBigint.java:103`

### `ValueBinary` — `org/h2/value/ValueBinary.java:16`

- `ValueBinary.get` — `org/h2/value/ValueBinary.java:34`
- `ValueBinary.getNoCopy` — `org/h2/value/ValueBinary.java:45`
- `ValueBinary.getSQL` — `org/h2/value/ValueBinary.java:69`
- `ValueBinary.getString` — `org/h2/value/ValueBinary.java:79`
- `ValueBinary.getType` — `org/h2/value/ValueBinary.java:54`
- `ValueBinary.getValueType` — `org/h2/value/ValueBinary.java:64`

### `ValueBlob` — `org/h2/value/ValueBlob.java:35`

- `ValueBlob.charLength` — `org/h2/value/ValueBlob.java:298`
- `ValueBlob.compareTypeSafe` — `org/h2/value/ValueBlob.java:170`
- `ValueBlob.copy` — `org/h2/value/ValueBlob.java:279`
- `ValueBlob.createSmall` — `org/h2/value/ValueBlob.java:44`
- `ValueBlob.createTempBlob` — `org/h2/value/ValueBlob.java:59`
- `ValueBlob.getInputStream` — `org/h2/value/ValueBlob.java:154`
- `ValueBlob.getReader` — `org/h2/value/ValueBlob.java:165`
- `ValueBlob.getSQL` — `org/h2/value/ValueBlob.java:235`
- `ValueBlob.getString` — `org/h2/value/ValueBlob.java:120`
- `ValueBlob.getValueType` — `org/h2/value/ValueBlob.java:115`
- `ValueBlob.octetLength` — `org/h2/value/ValueBlob.java:323`

### `ValueBoolean` — `org/h2/value/ValueBoolean.java:16`

- `ValueBoolean.compareTypeSafe` — `org/h2/value/ValueBoolean.java:122`
- `ValueBoolean.equals` — `org/h2/value/ValueBoolean.java:142`
- `ValueBoolean.get` — `org/h2/value/ValueBoolean.java:137`
- `ValueBoolean.getBigDecimal` — `org/h2/value/ValueBoolean.java:102`
- `ValueBoolean.getBigInteger` — `org/h2/value/ValueBoolean.java:97`
- `ValueBoolean.getBoolean` — `org/h2/value/ValueBoolean.java:72`
- `ValueBoolean.getByte` — `org/h2/value/ValueBoolean.java:77`
- `ValueBoolean.getDouble` — `org/h2/value/ValueBoolean.java:112`
- `ValueBoolean.getFloat` — `org/h2/value/ValueBoolean.java:107`
- `ValueBoolean.getInt` — `org/h2/value/ValueBoolean.java:87`
- `ValueBoolean.getLong` — `org/h2/value/ValueBoolean.java:92`
- `ValueBoolean.getMemory` — `org/h2/value/ValueBoolean.java:56`
- `ValueBoolean.getSQL` — `org/h2/value/ValueBoolean.java:62`
- `ValueBoolean.getShort` — `org/h2/value/ValueBoolean.java:82`
- `ValueBoolean.getString` — `org/h2/value/ValueBoolean.java:67`
- `ValueBoolean.getType` — `org/h2/value/ValueBoolean.java:46`
- `ValueBoolean.getValueType` — `org/h2/value/ValueBoolean.java:51`
- `ValueBoolean.hashCode` — `org/h2/value/ValueBoolean.java:127`
- `ValueBoolean.negate` — `org/h2/value/ValueBoolean.java:117`

### `ValueChar` — `org/h2/value/ValueChar.java:15`

- `ValueChar.compareTypeSafe` — `org/h2/value/ValueChar.java:27`
- `ValueChar.get` — `org/h2/value/ValueChar.java:47`
- `ValueChar.getSQL` — `org/h2/value/ValueChar.java:32`
- `ValueChar.getValueType` — `org/h2/value/ValueChar.java:22`

### `ValueClob` — `org/h2/value/ValueClob.java:36`

- `ValueClob.charLength` — `org/h2/value/ValueClob.java:338`
- `ValueClob.compareTypeSafe` — `org/h2/value/ValueClob.java:213`
- `ValueClob.copy` — `org/h2/value/ValueClob.java:319`
- `ValueClob.createSmall` — `org/h2/value/ValueClob.java:45`
- `ValueClob.createTempClob` — `org/h2/value/ValueClob.java:87`
- `ValueClob.getInputStream` — `org/h2/value/ValueClob.java:198`
- `ValueClob.getReader` — `org/h2/value/ValueClob.java:208`
- `ValueClob.getSQL` — `org/h2/value/ValueClob.java:277`
- `ValueClob.getString` — `org/h2/value/ValueClob.java:167`
- `ValueClob.getValueType` — `org/h2/value/ValueClob.java:162`
- `ValueClob.octetLength` — `org/h2/value/ValueClob.java:343`

### `ValueCollectionBase` — `org/h2/value/ValueCollectionBase.java:16`

- `ValueCollectionBase.compareWithNull` — `org/h2/value/ValueCollectionBase.java:47`
- `ValueCollectionBase.containsNull` — `org/h2/value/ValueCollectionBase.java:96`
- `ValueCollectionBase.getList` — `org/h2/value/ValueCollectionBase.java:29`
- `ValueCollectionBase.getMemory` — `org/h2/value/ValueCollectionBase.java:125`
- `ValueCollectionBase.hashCode` — `org/h2/value/ValueCollectionBase.java:34`

### `ValueDate` — `org/h2/value/ValueDate.java:16`

- `ValueDate.compareTypeSafe` — `org/h2/value/ValueDate.java:83`
- `ValueDate.equals` — `org/h2/value/ValueDate.java:88`
- `ValueDate.fromDateValue` — `org/h2/value/ValueDate.java:39`
- `ValueDate.getDateValue` — `org/h2/value/ValueDate.java:58`
- `ValueDate.getSQL` — `org/h2/value/ValueDate.java:78`
- `ValueDate.getString` — `org/h2/value/ValueDate.java:73`
- `ValueDate.getType` — `org/h2/value/ValueDate.java:63`
- `ValueDate.getValueType` — `org/h2/value/ValueDate.java:68`
- `ValueDate.hashCode` — `org/h2/value/ValueDate.java:93`
- `ValueDate.parse` — `org/h2/value/ValueDate.java:49`

### `ValueDecfloat` — `org/h2/value/ValueDecfloat.java:18`

- `ValueDecfloat.add` — `org/h2/value/ValueDecfloat.java:98`
- `ValueDecfloat.compareTypeSafe` — `org/h2/value/ValueDecfloat.java:251`
- `ValueDecfloat.divide` — `org/h2/value/ValueDecfloat.java:194`
- `ValueDecfloat.equals` — `org/h2/value/ValueDecfloat.java:319`
- `ValueDecfloat.get` — `org/h2/value/ValueDecfloat.java:351`
- `ValueDecfloat.getBigDecimal` — `org/h2/value/ValueDecfloat.java:280`
- `ValueDecfloat.getDouble` — `org/h2/value/ValueDecfloat.java:301`
- `ValueDecfloat.getFloat` — `org/h2/value/ValueDecfloat.java:288`
- `ValueDecfloat.getMemory` — `org/h2/value/ValueDecfloat.java:332`
- `ValueDecfloat.getSQL` — `org/h2/value/ValueDecfloat.java:64`
- `ValueDecfloat.getSignum` — `org/h2/value/ValueDecfloat.java:272`
- `ValueDecfloat.getString` — `org/h2/value/ValueDecfloat.java:50`
- `ValueDecfloat.getType` — `org/h2/value/ValueDecfloat.java:84`
- `ValueDecfloat.getValueType` — `org/h2/value/ValueDecfloat.java:93`
- `ValueDecfloat.hashCode` — `org/h2/value/ValueDecfloat.java:314`
- `ValueDecfloat.isFinite` — `org/h2/value/ValueDecfloat.java:341`
- `ValueDecfloat.modulus` — `org/h2/value/ValueDecfloat.java:235`
- `ValueDecfloat.multiply` — `org/h2/value/ValueDecfloat.java:140`
- `ValueDecfloat.negate` — `org/h2/value/ValueDecfloat.java:132`
- `ValueDecfloat.subtract` — `org/h2/value/ValueDecfloat.java:112`

### `ValueDouble` — `org/h2/value/ValueDouble.java:17`

- `ValueDouble.add` — `org/h2/value/ValueDouble.java:59`
- `ValueDouble.compareTypeSafe` — `org/h2/value/ValueDouble.java:127`
- `ValueDouble.divide` — `org/h2/value/ValueDouble.java:79`
- `ValueDouble.equals` — `org/h2/value/ValueDouble.java:189`
- `ValueDouble.get` — `org/h2/value/ValueDouble.java:176`
- `ValueDouble.getBigDecimal` — `org/h2/value/ValueDouble.java:137`
- `ValueDouble.getDouble` — `org/h2/value/ValueDouble.java:151`
- `ValueDouble.getFloat` — `org/h2/value/ValueDouble.java:146`
- `ValueDouble.getSQL` — `org/h2/value/ValueDouble.java:97`
- `ValueDouble.getSignum` — `org/h2/value/ValueDouble.java:132`
- `ValueDouble.getString` — `org/h2/value/ValueDouble.java:156`
- `ValueDouble.getType` — `org/h2/value/ValueDouble.java:117`
- `ValueDouble.getValueType` — `org/h2/value/ValueDouble.java:122`
- `ValueDouble.hashCode` — `org/h2/value/ValueDouble.java:161`
- `ValueDouble.modulus` — `org/h2/value/ValueDouble.java:88`
- `ValueDouble.multiply` — `org/h2/value/ValueDouble.java:74`
- `ValueDouble.negate` — `org/h2/value/ValueDouble.java:69`
- `ValueDouble.subtract` — `org/h2/value/ValueDouble.java:64`

### `ValueEnum` — `org/h2/value/ValueEnum.java:13`

- `ValueEnum.getEnumerators` — `org/h2/value/ValueEnum.java:27`
- `ValueEnum.getSQL` — `org/h2/value/ValueEnum.java:32`
- `ValueEnum.getType` — `org/h2/value/ValueEnum.java:23`

### `ValueEnumBase` — `org/h2/value/ValueEnumBase.java:20`

- `ValueEnumBase.add` — `org/h2/value/ValueEnumBase.java:31`
- `ValueEnumBase.compareTypeSafe` — `org/h2/value/ValueEnumBase.java:37`
- `ValueEnumBase.divide` — `org/h2/value/ValueEnumBase.java:42`
- `ValueEnumBase.equals` — `org/h2/value/ValueEnumBase.java:48`
- `ValueEnumBase.get` — `org/h2/value/ValueEnumBase.java:60`
- `ValueEnumBase.getBigDecimal` — `org/h2/value/ValueEnumBase.java:80`
- `ValueEnumBase.getBigInteger` — `org/h2/value/ValueEnumBase.java:75`
- `ValueEnumBase.getDouble` — `org/h2/value/ValueEnumBase.java:90`
- `ValueEnumBase.getFloat` — `org/h2/value/ValueEnumBase.java:85`
- `ValueEnumBase.getInt` — `org/h2/value/ValueEnumBase.java:65`
- `ValueEnumBase.getLong` — `org/h2/value/ValueEnumBase.java:70`
- `ValueEnumBase.getMemory` — `org/h2/value/ValueEnumBase.java:120`
- `ValueEnumBase.getSQL` — `org/h2/value/ValueEnumBase.java:100`
- `ValueEnumBase.getSignum` — `org/h2/value/ValueEnumBase.java:95`
- `ValueEnumBase.getString` — `org/h2/value/ValueEnumBase.java:105`
- `ValueEnumBase.getType` — `org/h2/value/ValueEnumBase.java:110`
- `ValueEnumBase.getValueType` — `org/h2/value/ValueEnumBase.java:115`
- `ValueEnumBase.hashCode` — `org/h2/value/ValueEnumBase.java:125`
- `ValueEnumBase.modulus` — `org/h2/value/ValueEnumBase.java:133`
- `ValueEnumBase.multiply` — `org/h2/value/ValueEnumBase.java:139`
- `ValueEnumBase.subtract` — `org/h2/value/ValueEnumBase.java:145`

### `ValueGeometry` — `org/h2/value/ValueGeometry.java:30`

- `ValueGeometry.fromEnvelope` — `org/h2/value/ValueGeometry.java:134`
- `ValueGeometry.get` — `org/h2/value/ValueGeometry.java:96`
- `ValueGeometry.getDimensionSystem` — `org/h2/value/ValueGeometry.java:181`
- `ValueGeometry.getEnvelopeNoCopy` — `org/h2/value/ValueGeometry.java:199`
- `ValueGeometry.getEnvelopeUnion` — `org/h2/value/ValueGeometry.java:225`
- `ValueGeometry.getFromEWKB` — `org/h2/value/ValueGeometry.java:120`
- `ValueGeometry.getFromGeometry` — `org/h2/value/ValueGeometry.java:81`
- `ValueGeometry.getGeometry` — `org/h2/value/ValueGeometry.java:146`
- `ValueGeometry.getGeometryType` — `org/h2/value/ValueGeometry.java:172`
- `ValueGeometry.getMemory` — `org/h2/value/ValueGeometry.java:257`
- `ValueGeometry.getSQL` — `org/h2/value/ValueGeometry.java:240`
- `ValueGeometry.getSRID` — `org/h2/value/ValueGeometry.java:190`
- `ValueGeometry.getString` — `org/h2/value/ValueGeometry.java:252`
- `ValueGeometry.getType` — `org/h2/value/ValueGeometry.java:230`
- `ValueGeometry.getTypeAndDimensionSystem` — `org/h2/value/ValueGeometry.java:163`
- `ValueGeometry.getValueType` — `org/h2/value/ValueGeometry.java:235`
- `ValueGeometry.intersectsBoundingBox` — `org/h2/value/ValueGeometry.java:215`

### `ValueInteger` — `org/h2/value/ValueInteger.java:20`

- `ValueInteger.add` — `org/h2/value/ValueInteger.java:75`
- `ValueInteger.compareTypeSafe` — `org/h2/value/ValueInteger.java:184`
- `ValueInteger.divide` — `org/h2/value/ValueInteger.java:110`
- `ValueInteger.equals` — `org/h2/value/ValueInteger.java:199`
- `ValueInteger.get` — `org/h2/value/ValueInteger.java:62`
- `ValueInteger.getBigDecimal` — `org/h2/value/ValueInteger.java:169`
- `ValueInteger.getBigInteger` — `org/h2/value/ValueInteger.java:164`
- `ValueInteger.getBytes` — `org/h2/value/ValueInteger.java:147`
- `ValueInteger.getDouble` — `org/h2/value/ValueInteger.java:179`
- `ValueInteger.getFloat` — `org/h2/value/ValueInteger.java:174`
- `ValueInteger.getInt` — `org/h2/value/ValueInteger.java:154`
- `ValueInteger.getLong` — `org/h2/value/ValueInteger.java:159`
- `ValueInteger.getSQL` — `org/h2/value/ValueInteger.java:132`
- `ValueInteger.getSignum` — `org/h2/value/ValueInteger.java:88`
- `ValueInteger.getString` — `org/h2/value/ValueInteger.java:189`
- `ValueInteger.getType` — `org/h2/value/ValueInteger.java:137`
- `ValueInteger.getValueType` — `org/h2/value/ValueInteger.java:142`
- `ValueInteger.hashCode` — `org/h2/value/ValueInteger.java:194`
- `ValueInteger.modulus` — `org/h2/value/ValueInteger.java:123`
- `ValueInteger.multiply` — `org/h2/value/ValueInteger.java:104`
- `ValueInteger.negate` — `org/h2/value/ValueInteger.java:93`
- `ValueInteger.subtract` — `org/h2/value/ValueInteger.java:98`

### `ValueInterval` — `org/h2/value/ValueInterval.java:27`

- `ValueInterval.add` — `org/h2/value/ValueInterval.java:381`
- `ValueInterval.compareTypeSafe` — `org/h2/value/ValueInterval.java:363`
- `ValueInterval.equals` — `org/h2/value/ValueInterval.java:350`
- `ValueInterval.from` — `org/h2/value/ValueInterval.java:89`
- `ValueInterval.getBigDecimal` — `org/h2/value/ValueInterval.java:264`
- `ValueInterval.getBigInteger` — `org/h2/value/ValueInterval.java:259`
- `ValueInterval.getDisplaySize` — `org/h2/value/ValueInterval.java:108`
- `ValueInterval.getDouble` — `org/h2/value/ValueInterval.java:284`
- `ValueInterval.getFloat` — `org/h2/value/ValueInterval.java:276`
- `ValueInterval.getInterval` — `org/h2/value/ValueInterval.java:296`
- `ValueInterval.getLeading` — `org/h2/value/ValueInterval.java:324`
- `ValueInterval.getLong` — `org/h2/value/ValueInterval.java:249`
- `ValueInterval.getMemory` — `org/h2/value/ValueInterval.java:180`
- `ValueInterval.getQualifier` — `org/h2/value/ValueInterval.java:305`
- `ValueInterval.getRemaining` — `org/h2/value/ValueInterval.java:334`
- `ValueInterval.getSQL` — `org/h2/value/ValueInterval.java:165`
- `ValueInterval.getSignum` — `org/h2/value/ValueInterval.java:376`
- `ValueInterval.getString` — `org/h2/value/ValueInterval.java:243`
- `ValueInterval.getType` — `org/h2/value/ValueInterval.java:170`
- `ValueInterval.getValueType` — `org/h2/value/ValueInterval.java:175`
- `ValueInterval.hashCode` — `org/h2/value/ValueInterval.java:339`
- `ValueInterval.isNegative` — `org/h2/value/ValueInterval.java:314`
- `ValueInterval.negate` — `org/h2/value/ValueInterval.java:393`
- `ValueInterval.subtract` — `org/h2/value/ValueInterval.java:387`

### `ValueJavaObject` — `org/h2/value/ValueJavaObject.java:16`

- `ValueJavaObject.getNoCopy` — `org/h2/value/ValueJavaObject.java:31`
- `ValueJavaObject.getSQL` — `org/h2/value/ValueJavaObject.java:54`
- `ValueJavaObject.getString` — `org/h2/value/ValueJavaObject.java:62`
- `ValueJavaObject.getType` — `org/h2/value/ValueJavaObject.java:44`
- `ValueJavaObject.getValueType` — `org/h2/value/ValueJavaObject.java:49`

### `ValueJson` — `org/h2/value/ValueJson.java:31`

- `ValueJson.fromJson` — `org/h2/value/ValueJson.java:124`
- `ValueJson.get` — `org/h2/value/ValueJson.java:197`
- `ValueJson.getDecomposition` — `org/h2/value/ValueJson.java:105`
- `ValueJson.getInternal` — `org/h2/value/ValueJson.java:262`
- `ValueJson.getItemType` — `org/h2/value/ValueJson.java:89`
- `ValueJson.getMemory` — `org/h2/value/ValueJson.java:290`
- `ValueJson.getSQL` — `org/h2/value/ValueJson.java:64`
- `ValueJson.getString` — `org/h2/value/ValueJson.java:80`
- `ValueJson.getType` — `org/h2/value/ValueJson.java:70`
- `ValueJson.getValueType` — `org/h2/value/ValueJson.java:75`

### `ValueLob` — `org/h2/value/ValueLob.java:35`

- `ValueLob.copy` — `org/h2/value/ValueLob.java:180`
- `ValueLob.copyToResult` — `org/h2/value/ValueLob.java:288`
- `ValueLob.equals` — `org/h2/value/ValueLob.java:265`
- `ValueLob.getBytes` — `org/h2/value/ValueLob.java:210`
- `ValueLob.getBytesNoCopy` — `org/h2/value/ValueLob.java:218`
- `ValueLob.getLobData` — `org/h2/value/ValueLob.java:279`
- `ValueLob.getMemory` — `org/h2/value/ValueLob.java:275`
- `ValueLob.getReader` — `org/h2/value/ValueLob.java:205`
- `ValueLob.getType` — `org/h2/value/ValueLob.java:183`
- `ValueLob.hashCode` — `org/h2/value/ValueLob.java:250`
- `ValueLob.isLinkedToTable` — `org/h2/value/ValueLob.java:160`
- `ValueLob.remove` — `org/h2/value/ValueLob.java:168`

### `ValueNull` — `org/h2/value/ValueNull.java:19`

- `ValueNull.compareTypeSafe` — `org/h2/value/ValueNull.java:137`
- `ValueNull.containsNull` — `org/h2/value/ValueNull.java:142`
- `ValueNull.equals` — `org/h2/value/ValueNull.java:152`
- `ValueNull.getBigDecimal` — `org/h2/value/ValueNull.java:122`
- `ValueNull.getBigInteger` — `org/h2/value/ValueNull.java:117`
- `ValueNull.getBoolean` — `org/h2/value/ValueNull.java:92`
- `ValueNull.getByte` — `org/h2/value/ValueNull.java:97`
- `ValueNull.getBytes` — `org/h2/value/ValueNull.java:77`
- `ValueNull.getDouble` — `org/h2/value/ValueNull.java:132`
- `ValueNull.getFloat` — `org/h2/value/ValueNull.java:127`
- `ValueNull.getInputStream` — `org/h2/value/ValueNull.java:82`
- `ValueNull.getInt` — `org/h2/value/ValueNull.java:107`
- `ValueNull.getLong` — `org/h2/value/ValueNull.java:112`
- `ValueNull.getMemory` — `org/h2/value/ValueNull.java:56`
- `ValueNull.getReader` — `org/h2/value/ValueNull.java:67`
- `ValueNull.getSQL` — `org/h2/value/ValueNull.java:41`
- `ValueNull.getShort` — `org/h2/value/ValueNull.java:102`
- `ValueNull.getString` — `org/h2/value/ValueNull.java:62`
- `ValueNull.getType` — `org/h2/value/ValueNull.java:46`
- `ValueNull.getValueType` — `org/h2/value/ValueNull.java:51`
- `ValueNull.hashCode` — `org/h2/value/ValueNull.java:147`

### `ValueNumeric` — `org/h2/value/ValueNumeric.java:19`

- `ValueNumeric.add` — `org/h2/value/ValueNumeric.java:82`
- `ValueNumeric.compareTypeSafe` — `org/h2/value/ValueNumeric.java:120`
- `ValueNumeric.divide` — `org/h2/value/ValueNumeric.java:102`
- `ValueNumeric.equals` — `org/h2/value/ValueNumeric.java:150`
- `ValueNumeric.get` — `org/h2/value/ValueNumeric.java:165`
- `ValueNumeric.getAnyScale` — `org/h2/value/ValueNumeric.java:182`
- `ValueNumeric.getBigDecimal` — `org/h2/value/ValueNumeric.java:130`
- `ValueNumeric.getDouble` — `org/h2/value/ValueNumeric.java:140`
- `ValueNumeric.getFloat` — `org/h2/value/ValueNumeric.java:135`
- `ValueNumeric.getMemory` — `org/h2/value/ValueNumeric.java:155`
- `ValueNumeric.getSQL` — `org/h2/value/ValueNumeric.java:58`
- `ValueNumeric.getSignum` — `org/h2/value/ValueNumeric.java:125`
- `ValueNumeric.getString` — `org/h2/value/ValueNumeric.java:53`
- `ValueNumeric.getType` — `org/h2/value/ValueNumeric.java:68`
- `ValueNumeric.getValueType` — `org/h2/value/ValueNumeric.java:77`
- `ValueNumeric.hashCode` — `org/h2/value/ValueNumeric.java:145`
- `ValueNumeric.modulus` — `org/h2/value/ValueNumeric.java:111`
- `ValueNumeric.multiply` — `org/h2/value/ValueNumeric.java:97`
- `ValueNumeric.negate` — `org/h2/value/ValueNumeric.java:92`
- `ValueNumeric.setScale` — `org/h2/value/ValueNumeric.java:211`
- `ValueNumeric.subtract` — `org/h2/value/ValueNumeric.java:87`

### `ValueReal` — `org/h2/value/ValueReal.java:17`

- `ValueReal.add` — `org/h2/value/ValueReal.java:59`
- `ValueReal.compareTypeSafe` — `org/h2/value/ValueReal.java:127`
- `ValueReal.divide` — `org/h2/value/ValueReal.java:79`
- `ValueReal.equals` — `org/h2/value/ValueReal.java:189`
- `ValueReal.get` — `org/h2/value/ValueReal.java:176`
- `ValueReal.getBigDecimal` — `org/h2/value/ValueReal.java:137`
- `ValueReal.getDouble` — `org/h2/value/ValueReal.java:152`
- `ValueReal.getFloat` — `org/h2/value/ValueReal.java:147`
- `ValueReal.getSQL` — `org/h2/value/ValueReal.java:97`
- `ValueReal.getSignum` — `org/h2/value/ValueReal.java:132`
- `ValueReal.getString` — `org/h2/value/ValueReal.java:157`
- `ValueReal.getType` — `org/h2/value/ValueReal.java:117`
- `ValueReal.getValueType` — `org/h2/value/ValueReal.java:122`
- `ValueReal.hashCode` — `org/h2/value/ValueReal.java:162`
- `ValueReal.modulus` — `org/h2/value/ValueReal.java:88`
- `ValueReal.multiply` — `org/h2/value/ValueReal.java:74`
- `ValueReal.negate` — `org/h2/value/ValueReal.java:69`
- `ValueReal.subtract` — `org/h2/value/ValueReal.java:64`

### `ValueRow` — `org/h2/value/ValueRow.java:20`

- `ValueRow.cloneWithOrder` — `org/h2/value/ValueRow.java:154`
- `ValueRow.compareTypeSafe` — `org/h2/value/ValueRow.java:115`
- `ValueRow.equals` — `org/h2/value/ValueRow.java:185`
- `ValueRow.get` — `org/h2/value/ValueRow.java:50`
- `ValueRow.getResult` — `org/h2/value/ValueRow.java:104`
- `ValueRow.getSQL` — `org/h2/value/ValueRow.java:136`
- `ValueRow.getString` — `org/h2/value/ValueRow.java:93`
- `ValueRow.getType` — `org/h2/value/ValueRow.java:79`
- `ValueRow.getValueType` — `org/h2/value/ValueRow.java:88`

### `ValueSmallint` — `org/h2/value/ValueSmallint.java:18`

- `ValueSmallint.add` — `org/h2/value/ValueSmallint.java:43`
- `ValueSmallint.compareTypeSafe` — `org/h2/value/ValueSmallint.java:156`
- `ValueSmallint.divide` — `org/h2/value/ValueSmallint.java:79`
- `ValueSmallint.equals` — `org/h2/value/ValueSmallint.java:181`
- `ValueSmallint.get` — `org/h2/value/ValueSmallint.java:176`
- `ValueSmallint.getBigDecimal` — `org/h2/value/ValueSmallint.java:141`
- `ValueSmallint.getBigInteger` — `org/h2/value/ValueSmallint.java:136`
- `ValueSmallint.getBytes` — `org/h2/value/ValueSmallint.java:115`
- `ValueSmallint.getDouble` — `org/h2/value/ValueSmallint.java:151`
- `ValueSmallint.getFloat` — `org/h2/value/ValueSmallint.java:146`
- `ValueSmallint.getInt` — `org/h2/value/ValueSmallint.java:126`
- `ValueSmallint.getLong` — `org/h2/value/ValueSmallint.java:131`
- `ValueSmallint.getSQL` — `org/h2/value/ValueSmallint.java:97`
- `ValueSmallint.getShort` — `org/h2/value/ValueSmallint.java:121`
- `ValueSmallint.getSignum` — `org/h2/value/ValueSmallint.java:57`
- `ValueSmallint.getString` — `org/h2/value/ValueSmallint.java:161`
- `ValueSmallint.getType` — `org/h2/value/ValueSmallint.java:105`
- `ValueSmallint.getValueType` — `org/h2/value/ValueSmallint.java:110`
- `ValueSmallint.hashCode` — `org/h2/value/ValueSmallint.java:166`
- `ValueSmallint.modulus` — `org/h2/value/ValueSmallint.java:88`
- `ValueSmallint.multiply` — `org/h2/value/ValueSmallint.java:73`
- `ValueSmallint.negate` — `org/h2/value/ValueSmallint.java:62`
- `ValueSmallint.subtract` — `org/h2/value/ValueSmallint.java:67`

### `ValueTime` — `org/h2/value/ValueTime.java:18`

- `ValueTime.add` — `org/h2/value/ValueTime.java:142`
- `ValueTime.compareTypeSafe` — `org/h2/value/ValueTime.java:127`
- `ValueTime.divide` — `org/h2/value/ValueTime.java:159`
- `ValueTime.equals` — `org/h2/value/ValueTime.java:132`
- `ValueTime.fromNanos` — `org/h2/value/ValueTime.java:70`
- `ValueTime.getNanos` — `org/h2/value/ValueTime.java:102`
- `ValueTime.getSQL` — `org/h2/value/ValueTime.java:122`
- `ValueTime.getString` — `org/h2/value/ValueTime.java:117`
- `ValueTime.getType` — `org/h2/value/ValueTime.java:107`
- `ValueTime.getValueType` — `org/h2/value/ValueTime.java:112`
- `ValueTime.hashCode` — `org/h2/value/ValueTime.java:137`
- `ValueTime.multiply` — `org/h2/value/ValueTime.java:154`
- `ValueTime.parse` — `org/h2/value/ValueTime.java:90`
- `ValueTime.subtract` — `org/h2/value/ValueTime.java:148`

### `ValueTimeTimeZone` — `org/h2/value/ValueTimeTimeZone.java:16`

- `ValueTimeTimeZone.compareTypeSafe` — `org/h2/value/ValueTimeTimeZone.java:139`
- `ValueTimeTimeZone.equals` — `org/h2/value/ValueTimeTimeZone.java:146`
- `ValueTimeTimeZone.fromNanos` — `org/h2/value/ValueTimeTimeZone.java:59`
- `ValueTimeTimeZone.getMemory` — `org/h2/value/ValueTimeTimeZone.java:120`
- `ValueTimeTimeZone.getNanos` — `org/h2/value/ValueTimeTimeZone.java:96`
- `ValueTimeTimeZone.getSQL` — `org/h2/value/ValueTimeTimeZone.java:130`
- `ValueTimeTimeZone.getString` — `org/h2/value/ValueTimeTimeZone.java:125`
- `ValueTimeTimeZone.getTimeZoneOffsetSeconds` — `org/h2/value/ValueTimeTimeZone.java:105`
- `ValueTimeTimeZone.getType` — `org/h2/value/ValueTimeTimeZone.java:110`
- `ValueTimeTimeZone.getValueType` — `org/h2/value/ValueTimeTimeZone.java:115`
- `ValueTimeTimeZone.hashCode` — `org/h2/value/ValueTimeTimeZone.java:157`
- `ValueTimeTimeZone.parse` — `org/h2/value/ValueTimeTimeZone.java:85`

### `ValueTimestamp` — `org/h2/value/ValueTimestamp.java:16`

- `ValueTimestamp.add` — `org/h2/value/ValueTimestamp.java:177`
- `ValueTimestamp.compareTypeSafe` — `org/h2/value/ValueTimestamp.java:151`
- `ValueTimestamp.equals` — `org/h2/value/ValueTimestamp.java:161`
- `ValueTimestamp.fromDateValueAndNanos` — `org/h2/value/ValueTimestamp.java:69`
- `ValueTimestamp.getDateValue` — `org/h2/value/ValueTimestamp.java:98`
- `ValueTimestamp.getISOString` — `org/h2/value/ValueTimestamp.java:136`
- `ValueTimestamp.getMemory` — `org/h2/value/ValueTimestamp.java:122`
- `ValueTimestamp.getSQL` — `org/h2/value/ValueTimestamp.java:141`
- `ValueTimestamp.getString` — `org/h2/value/ValueTimestamp.java:127`
- `ValueTimestamp.getTimeNanos` — `org/h2/value/ValueTimestamp.java:107`
- `ValueTimestamp.getType` — `org/h2/value/ValueTimestamp.java:112`
- `ValueTimestamp.getValueType` — `org/h2/value/ValueTimestamp.java:117`
- `ValueTimestamp.hashCode` — `org/h2/value/ValueTimestamp.java:172`
- `ValueTimestamp.parse` — `org/h2/value/ValueTimestamp.java:84`
- `ValueTimestamp.subtract` — `org/h2/value/ValueTimestamp.java:190`

### `ValueTimestampTimeZone` — `org/h2/value/ValueTimestampTimeZone.java:16`

- `ValueTimestampTimeZone.compareTypeSafe` — `org/h2/value/ValueTimestampTimeZone.java:172`
- `ValueTimestampTimeZone.equals` — `org/h2/value/ValueTimestampTimeZone.java:202`
- `ValueTimestampTimeZone.fromDateValueAndNanos` — `org/h2/value/ValueTimestampTimeZone.java:77`
- `ValueTimestampTimeZone.getDateValue` — `org/h2/value/ValueTimestampTimeZone.java:108`
- `ValueTimestampTimeZone.getISOString` — `org/h2/value/ValueTimestampTimeZone.java:156`
- `ValueTimestampTimeZone.getMemory` — `org/h2/value/ValueTimestampTimeZone.java:141`
- `ValueTimestampTimeZone.getSQL` — `org/h2/value/ValueTimestampTimeZone.java:161`
- `ValueTimestampTimeZone.getString` — `org/h2/value/ValueTimestampTimeZone.java:147`
- `ValueTimestampTimeZone.getTimeNanos` — `org/h2/value/ValueTimestampTimeZone.java:117`
- `ValueTimestampTimeZone.getTimeZoneOffsetSeconds` — `org/h2/value/ValueTimestampTimeZone.java:126`
- `ValueTimestampTimeZone.getType` — `org/h2/value/ValueTimestampTimeZone.java:131`
- `ValueTimestampTimeZone.getValueType` — `org/h2/value/ValueTimestampTimeZone.java:136`
- `ValueTimestampTimeZone.hashCode` — `org/h2/value/ValueTimestampTimeZone.java:214`
- `ValueTimestampTimeZone.parse` — `org/h2/value/ValueTimestampTimeZone.java:94`

### `ValueTinyint` — `org/h2/value/ValueTinyint.java:18`

- `ValueTinyint.add` — `org/h2/value/ValueTinyint.java:53`
- `ValueTinyint.compareTypeSafe` — `org/h2/value/ValueTinyint.java:176`
- `ValueTinyint.divide` — `org/h2/value/ValueTinyint.java:89`
- `ValueTinyint.equals` — `org/h2/value/ValueTinyint.java:201`
- `ValueTinyint.get` — `org/h2/value/ValueTinyint.java:196`
- `ValueTinyint.getBigDecimal` — `org/h2/value/ValueTinyint.java:161`
- `ValueTinyint.getBigInteger` — `org/h2/value/ValueTinyint.java:156`
- `ValueTinyint.getByte` — `org/h2/value/ValueTinyint.java:136`
- `ValueTinyint.getBytes` — `org/h2/value/ValueTinyint.java:131`
- `ValueTinyint.getDouble` — `org/h2/value/ValueTinyint.java:171`
- `ValueTinyint.getFloat` — `org/h2/value/ValueTinyint.java:166`
- `ValueTinyint.getInt` — `org/h2/value/ValueTinyint.java:146`
- `ValueTinyint.getLong` — `org/h2/value/ValueTinyint.java:151`
- `ValueTinyint.getMemory` — `org/h2/value/ValueTinyint.java:125`
- `ValueTinyint.getSQL` — `org/h2/value/ValueTinyint.java:107`
- `ValueTinyint.getShort` — `org/h2/value/ValueTinyint.java:141`
- `ValueTinyint.getSignum` — `org/h2/value/ValueTinyint.java:67`
- `ValueTinyint.getString` — `org/h2/value/ValueTinyint.java:181`
- `ValueTinyint.getType` — `org/h2/value/ValueTinyint.java:115`
- `ValueTinyint.getValueType` — `org/h2/value/ValueTinyint.java:120`
- `ValueTinyint.hashCode` — `org/h2/value/ValueTinyint.java:186`
- `ValueTinyint.modulus` — `org/h2/value/ValueTinyint.java:98`
- `ValueTinyint.multiply` — `org/h2/value/ValueTinyint.java:83`
- `ValueTinyint.negate` — `org/h2/value/ValueTinyint.java:72`

### `ValueToObjectConverter` — `org/h2/value/ValueToObjectConverter.java:54`

- `ValueToObjectConverter.getDefaultClass` — `org/h2/value/ValueToObjectConverter.java:403`
- `ValueToObjectConverter.objectToValue` — `org/h2/value/ValueToObjectConverter.java:85`
- `ValueToObjectConverter.readValue` — `org/h2/value/ValueToObjectConverter.java:624`
- `ValueToObjectConverter.valueToDefaultArray` — `org/h2/value/ValueToObjectConverter.java:603`
- `ValueToObjectConverter.valueToDefaultObject` — `org/h2/value/ValueToObjectConverter.java:502`
- `ValueToObjectConverter.valueToObject` — `org/h2/value/ValueToObjectConverter.java:284`

### `ValueToObjectConverter2` — `org/h2/value/ValueToObjectConverter2.java:48`

- `ValueToObjectConverter2.classToType` — `org/h2/value/ValueToObjectConverter2.java:57`
- `ValueToObjectConverter2.readValue` — `org/h2/value/ValueToObjectConverter2.java:136`

### `ValueUuid` — `org/h2/value/ValueUuid.java:23`

- `ValueUuid.charLength` — `org/h2/value/ValueUuid.java:232`
- `ValueUuid.compareTypeSafe` — `org/h2/value/ValueUuid.java:186`
- `ValueUuid.equals` — `org/h2/value/ValueUuid.java:196`
- `ValueUuid.get` — `org/h2/value/ValueUuid.java:83`
- `ValueUuid.getBytes` — `org/h2/value/ValueUuid.java:173`
- `ValueUuid.getHigh` — `org/h2/value/ValueUuid.java:218`
- `ValueUuid.getLow` — `org/h2/value/ValueUuid.java:227`
- `ValueUuid.getMemory` — `org/h2/value/ValueUuid.java:158`
- `ValueUuid.getNewRandom` — `org/h2/value/ValueUuid.java:55`
- `ValueUuid.getSQL` — `org/h2/value/ValueUuid.java:148`
- `ValueUuid.getString` — `org/h2/value/ValueUuid.java:168`
- `ValueUuid.getType` — `org/h2/value/ValueUuid.java:153`
- `ValueUuid.getUuid` — `org/h2/value/ValueUuid.java:209`
- `ValueUuid.getValueType` — `org/h2/value/ValueUuid.java:163`
- `ValueUuid.hashCode` — `org/h2/value/ValueUuid.java:44`
- `ValueUuid.octetLength` — `org/h2/value/ValueUuid.java:237`

### `ValueVarbinary` — `org/h2/value/ValueVarbinary.java:16`

- `ValueVarbinary.get` — `org/h2/value/ValueVarbinary.java:39`
- `ValueVarbinary.getNoCopy` — `org/h2/value/ValueVarbinary.java:54`
- `ValueVarbinary.getString` — `org/h2/value/ValueVarbinary.java:81`
- `ValueVarbinary.getType` — `org/h2/value/ValueVarbinary.java:66`
- `ValueVarbinary.getValueType` — `org/h2/value/ValueVarbinary.java:76`

### `ValueVarchar` — `org/h2/value/ValueVarchar.java:15`

- `ValueVarchar.get` — `org/h2/value/ValueVarchar.java:43`
- `ValueVarchar.getSQL` — `org/h2/value/ValueVarchar.java:28`
- `ValueVarchar.getValueType` — `org/h2/value/ValueVarchar.java:33`

### `ValueVarcharIgnoreCase` — `org/h2/value/ValueVarcharIgnoreCase.java:15`

- `ValueVarcharIgnoreCase.compareTypeSafe` — `org/h2/value/ValueVarcharIgnoreCase.java:34`
- `ValueVarcharIgnoreCase.equals` — `org/h2/value/ValueVarcharIgnoreCase.java:39`
- `ValueVarcharIgnoreCase.get` — `org/h2/value/ValueVarcharIgnoreCase.java:69`
- `ValueVarcharIgnoreCase.getSQL` — `org/h2/value/ValueVarcharIgnoreCase.java:54`
- `ValueVarcharIgnoreCase.getValueType` — `org/h2/value/ValueVarcharIgnoreCase.java:29`
- `ValueVarcharIgnoreCase.hashCode` — `org/h2/value/ValueVarcharIgnoreCase.java:45`

### `VersionedValue` — `org/h2/value/VersionedValue.java:14`

- `VersionedValue.getCommittedValue` — `org/h2/value/VersionedValue.java:39`
- `VersionedValue.getCurrentValue` — `org/h2/value/VersionedValue.java:34`
- `VersionedValue.getEntryId` — `org/h2/value/VersionedValue.java:29`
- `VersionedValue.getOperationId` — `org/h2/value/VersionedValue.java:25`
- `VersionedValue.isCommitted` — `org/h2/value/VersionedValue.java:21`

## org.h2.value.lob

### `LobData` — `org/h2/value/lob/LobData.java:16`

- `LobData.getDataHandler` — `org/h2/value/lob/LobData.java:28`
- `LobData.getInputStream` — `org/h2/value/lob/LobData.java:26`
- `LobData.getMemory` — `org/h2/value/lob/LobData.java:49`
- `LobData.isLinkedToTable` — `org/h2/value/lob/LobData.java:32`
- `LobData.remove` — `org/h2/value/lob/LobData.java:41`

### `LobDataDatabase` — `org/h2/value/lob/LobDataDatabase.java:18`

- `LobDataDatabase.getDataHandler` — `org/h2/value/lob/LobDataDatabase.java:77`
- `LobDataDatabase.getInputStream` — `org/h2/value/lob/LobDataDatabase.java:68`
- `LobDataDatabase.getLobId` — `org/h2/value/lob/LobDataDatabase.java:63`
- `LobDataDatabase.getTableId` — `org/h2/value/lob/LobDataDatabase.java:59`
- `LobDataDatabase.isLinkedToTable` — `org/h2/value/lob/LobDataDatabase.java:50`
- `LobDataDatabase.remove` — `org/h2/value/lob/LobDataDatabase.java:37`
- `LobDataDatabase.toString` — `org/h2/value/lob/LobDataDatabase.java:82`

### `LobDataFetchOnDemand` — `org/h2/value/lob/LobDataFetchOnDemand.java:19`

- `LobDataFetchOnDemand.getDataHandler` — `org/h2/value/lob/LobDataFetchOnDemand.java:75`
- `LobDataFetchOnDemand.getInputStream` — `org/h2/value/lob/LobDataFetchOnDemand.java:70`
- `LobDataFetchOnDemand.getLobId` — `org/h2/value/lob/LobDataFetchOnDemand.java:65`
- `LobDataFetchOnDemand.getTableId` — `org/h2/value/lob/LobDataFetchOnDemand.java:61`
- `LobDataFetchOnDemand.isLinkedToTable` — `org/h2/value/lob/LobDataFetchOnDemand.java:52`
- `LobDataFetchOnDemand.toString` — `org/h2/value/lob/LobDataFetchOnDemand.java:80`

### `LobDataFile` — `org/h2/value/lob/LobDataFile.java:22`

- `LobDataFile.getDataHandler` — `org/h2/value/lob/LobDataFile.java:63`
- `LobDataFile.getInputStream` — `org/h2/value/lob/LobDataFile.java:55`
- `LobDataFile.remove` — `org/h2/value/lob/LobDataFile.java:41`
- `LobDataFile.toString` — `org/h2/value/lob/LobDataFile.java:68`

### `LobDataInMemory` — `org/h2/value/lob/LobDataInMemory.java:14`

- `LobDataInMemory.getInputStream` — `org/h2/value/lob/LobDataInMemory.java:29`
- `LobDataInMemory.getMemory` — `org/h2/value/lob/LobDataInMemory.java:43`
- `LobDataInMemory.getSmall` — `org/h2/value/lob/LobDataInMemory.java:38`

总计：58 个公开包、721 个实质单元、6015 个公开 API。
