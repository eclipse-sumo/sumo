<?xml version="1.0" encoding="UTF-8"?>
<sc id="1" name="Junc1">
    <signaldisplays>
        <display id="1" name="Red" state="RED"/>
        <display id="3" name="Green" state="GREEN"/>
        <display id="4" name="Amber" state="AMBER"/>
        <display id="6" name="Off" state="OFF"/>
    </signaldisplays>
    <signalsequences>
        <signalsequence id="1" name="Red-Green-Amber">
            <state display="1"/>
            <state display="3"/>
            <state display="4"/>
        </signalsequence>
        <signalsequence id="2" name="Off-Red">
            <state display="6"/>
            <state display="1"/>
        </signalsequence>
    </signalsequences>
    <sgs>
        <sg id="1" defaultSignalSequence="1"/>
        <sg id="2" defaultSignalSequence="1"/>
    </sgs>
    <progs>
        <prog id="1" cycletime="40000" name="day">
            <sgs>
                <sg sg_id="2" signal_sequence="1">
                    <fixedstates>
                        <fixedstate display="4" duration="3000"/>
                    </fixedstates>
                    <cmds>
                        <cmd display="3" begin="20000"/>
                        <cmd display="1" begin="37000"/>
                    </cmds>
                </sg>
                <sg sg_id="1" signal_sequence="1">
                    <fixedstates>
                        <fixedstate display="4" duration="3000"/>
                    </fixedstates>
                    <cmds>
                        <cmd display="3" begin="0"/>
                        <cmd display="1" begin="17000"/>
                    </cmds>
                </sg>
            </sgs>
        </prog>
        <prog id="2" cycletime="30000" name="night">
            <sgs>
                <sg sg_id="1" signal_sequence="2">
                    <fixedstates/>
                    <cmds>
                        <cmd display="6" begin="0"/>
                        <cmd display="1" begin="25000"/>
                    </cmds>
                </sg>
                <sg sg_id="2" signal_sequence="2">
                    <fixedstates/>
                    <cmds>
                        <cmd display="1" begin="0"/>
                        <cmd display="6" begin="25000"/>
                    </cmds>
                </sg>
            </sgs>
        </prog>
    </progs>
</sc>
