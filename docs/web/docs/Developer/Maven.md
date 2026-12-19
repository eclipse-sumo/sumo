---
title: Maven
---

The Eclipse SUMO project provides the jar files for `libsumo` and `libtraci` in a public Eclipse Nexus instance.
The Nexus instance is available [here](https://repo.eclipse.org). They can be used in `maven` builds.
More information on the repository hosted by the Eclipse Foundation can be found [here](https://wiki.eclipse.org/Services/Nexus).

## Building Java Bindings

The default CMake build compiles the native JNI libraries when CMake finds SWIG and the Java development tools. Packaging the Java archives requires Maven and an explicit target build:

```sh
cmake --build build --target libsumo-jar libtraci-jar
```

The explicit targets run Maven even when the JNI libraries are up to date. This recreates missing archives and incorporates changes to the packaging scripts.

## Pulling Artifacts

You can decide, if you want to use *release* or *snapshot* builds of `libsumo` or `libtraci`.

 - Release builds: https://repo.eclipse.org/content/repositories/sumo-releases/
 - Snapshot builds: https://repo.eclipse.org/content/repositories/sumo-snapshots/

In order to use those repositories in your `pom.xml` file, you just have to add one of the repositories to your configuration inside the `<project>` element.

```xml
<repositories>
    <repository>
        <id>eclipse-sumo</id>
        <name>Public Eclipse SUMO Nexus</name>
        <url>https://repo.eclipse.org/content/repositories/sumo-releases/</url>
    </repository>
</repositories>
```
or
```xml
<repositories>
    <repository>
        <id>eclipse-sumo</id>
        <name>Public Eclipse SUMO Nexus</name>
        <url>https://repo.eclipse.org/content/repositories/sumo-snapshots/</url>
    </repository>
</repositories>
```
You are then able to reference `libsumo` or `libtraci` as a dependency in our `pom.xml` file.
```xml
<dependencies>
   ...
   <dependency>
      <groupId>org.eclipse.sumo</groupId>
      <artifactId>libsumo</artifactId>
      <version>1.10.0-SNAPSHOT</version>
   </dependency>
   ...
   <dependency>
      <groupId>org.eclipse.sumo</groupId>
      <artifactId>libtraci</artifactId>
      <version>1.10.0-SNAPSHOT</version>
   </dependency>
   ...
</dependencies>
```
