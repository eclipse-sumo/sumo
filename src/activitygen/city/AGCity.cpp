/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2010-2026 German Aerospace Center (DLR) and others.
// activitygen module
// Copyright 2010 TUM (Technische Universitaet Muenchen, http://www.tum.de/)
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    AGCity.cpp
/// @author  Piotr Woznica
/// @author  Daniel Krajzewicz
/// @author  Michael Behrisch
/// @author  Walter Bamberger
/// @author  Jakob Erdmann
/// @date    July 2010
///
// City class that contains all other objects of the city: in particular
// streets, households, bus lines, work positions and school
/****************************************************************************/
#include <config.h>

#include <algorithm>
#include <iostream>
#include <vector>
#include <string>
#include <map>
#include <set>
#include <iomanip>
#include <utils/common/StdDefs.h>
#include <utils/common/RandHelper.h>
#include <utils/common/SUMOVehicleClass.h>
#include <utils/options/OptionsCont.h>
#include <router/RONet.h>
#include <router/ROEdge.h>
#include "AGAdult.h"
#include "AGStreet.h"
#include "AGWorkPosition.h"
#include "AGCity.h"
//#define DRIVING_LICENSE_AGE 18


// ===========================================================================
// method definitions
// ===========================================================================
void
AGCity::completeStreets() {
    if (streetsCompleted) {
        return;
    } else {
        streetsCompleted = true;
    }

    double pop = 0, work = 0;
    std::vector<AGStreet*>::iterator it;

    for (it = streets.begin(); it != streets.end(); ++it) {
        pop += (*it)->getPopulation();
        work += (*it)->getWorkplaceNumber();
        if (((*it)->getPermissions() & SVC_PASSENGER) == SVC_PASSENGER) {
            passengerStreets.push_back(*it);
        }
    }
    statData.factorInhabitants = (double)statData.inhabitants / pop;
    //can be improved with other input data
    double neededWorkPositionsInCity = (1.0 - statData.unemployement)
                                       * ((double)statData.getPeopleYoungerThan(statData.limitAgeRetirement)
                                          - (double)statData.getPeopleYoungerThan(statData.limitAgeChildren))
                                       + (double)statData.incomingTraffic;
    // by default laborDemand = 1.05. We generate 5% more work positions that really needed to avoid any expensive research of random work positions
    neededWorkPositionsInCity *= statData.laborDemand;
    statData.workPositions = (int)neededWorkPositionsInCity;
    statData.factorWorkPositions = neededWorkPositionsInCity / (double) work;

    for (it = streets.begin(); it != streets.end(); ++it) {
        (*it)->setPopulation((*it)->getPopulation() * statData.factorInhabitants);
        (*it)->setWorkplaceNumber((*it)->getWorkplaceNumber() * statData.factorWorkPositions);
    }

    //completing streets from edges of the network not handled/present in STAT file (no population no work position)
    for (const auto& itE : net->getEdgeMap()) {
        std::vector<AGStreet*>::iterator itS;
        for (itS = streets.begin(); itS != streets.end(); ++itS) {
            if (*itS == itE.second) {
                break;
            }
        }
        //if this edge isn't represented by a street
        AGStreet* const street = dynamic_cast<AGStreet*>(itE.second);
        if (itS == streets.end() && street != nullptr && !street->isInternal()) {
            streets.push_back(street);
            if (street->allows(SVC_PASSENGER)) {
                passengerStreets.push_back(street);
            }
        }
    }
}

void
AGCity::generateWorkPositions() {
    std::vector<AGStreet*>::iterator it;
    int workPositionCounter = 0;
    try {
        for (it = streets.begin(); it != streets.end(); ++it) {
            for (int i = 0; i < (*it)->getWorkplaceNumber(); ++i) {
                workPositions.push_back(AGWorkPosition(&statData, **it));
                ++workPositionCounter;
            }
        }
    } catch (const std::bad_alloc&) {
        std::cout << "Number of work positions at bad_alloc exception: " << workPositionCounter << std::endl;
        throw;
    }
    //std::cout << "Inner work positions done. " << workPositionCounter << " generated." << std::endl;

    // Work positions outside the city
    generateOutgoingWP();
    std::cout << "--> work position:" << std::endl;
    std::cout << "  |-> in city: " << workPositionCounter << std::endl;
    std::cout << "  |-> out city: " << statData.workPositions - workPositionCounter << std::endl;
    std::cout << "  |-> in+out city: " << statData.workPositions << std::endl;
}

void
AGCity::generateOutgoingWP() {
    // work positions outside the city
    double nbrWorkers = static_cast<double>(statData.getPeopleYoungerThan(statData.limitAgeRetirement) - statData.getPeopleYoungerThan(statData.limitAgeChildren));
    if (nbrWorkers <= 0) {
        return;
    }
    nbrWorkers *= (1.0 - statData.unemployement);
    /**
     * N_out = N_in * (ProportionOut / (1 - ProportionOut)) = N_out = N_in * (Noutworkers / (Nworkers - Noutworkers))
     */
    int nbrOutWorkPositions = (int)((double)workPositions.size() * (double)statData.outgoingTraffic / (nbrWorkers - (double)statData.outgoingTraffic));

    if (cityGates.empty()) {
        statData.workPositions = static_cast<int>(workPositions.size());
        return;
    }

    for (int i = 0; i < nbrOutWorkPositions; ++i) {
        int posi = statData.getRandomCityGateByOutgoing();
        workPositions.push_back(AGWorkPosition(&statData, cityGates[posi].getStreet(), cityGates[posi].getPosition()));
    }
    //cout << "outgoing traffic: " << statData.outgoingTraffic << std::endl;
    //cout << "total number of workers in the city: " << nbrWorkers << std::endl;
    //cout << "work positions out side the city: " << nbrOutWorkPositions << std::endl;
    //cout << "work positions in and out of the city: " << workPositions.size() << std::endl;
    statData.workPositions = static_cast<int>(workPositions.size());
}

void
AGCity::completeBusLines() {
    std::list<AGBusLine>::iterator it;
    for (it = busLines.begin(); it != busLines.end(); ++it) {
        //it->generateOpositDirection();
        it->setBusNames();
    }
}

void
AGCity::generatePopulation() {
    std::vector<AGStreet*>::iterator it;
    double people = 0;
    nbrCars = 0;
    int idHouseholds = 0;
    std::vector<int> numAdults(statData.households);
    std::vector<int> numChilds(statData.households);
    int totalChildrenLeft = statData.inhabitants - statData.getPeopleOlderThan(statData.limitAgeChildren);
    const double retiredProb = statData.getPeopleOlderThan(statData.limitAgeRetirement) / statData.getPeopleOlderThan(statData.limitAgeChildren);
    for (int i = 0; i < statData.households; i++) {
        numAdults[i] = 1;
        numChilds[i] = 0;
        if (RandHelper::rand() < retiredProb) {
            numAdults[i] = -numAdults[i];
        } else if (totalChildrenLeft > 0) {
            numChilds[i] = statData.getPoissonsNumberOfChildren(statData.meanNbrChildren);
            totalChildrenLeft -= numChilds[i];
        }
    }
    //compensate with adults for too many / missing children
    const int numSecondPers = statData.getPeopleOlderThan(statData.limitAgeChildren) - statData.households + totalChildrenLeft;
    for (int i = 0; i < numSecondPers; i++) {
        int index = i % numAdults.size();
        if (numAdults[index] >= 0) {
            numAdults[index] += 1;
        } else {
            numAdults[index] -= 1;
        }
    }
    for (it = streets.begin(); it != streets.end(); ++it) {
        people += (*it)->getPopulation();
        while (people > 0 && idHouseholds < (int)numAdults.size()) {
            int i = RandHelper::rand((int)numAdults.size() - idHouseholds);
            ++idHouseholds;
            households.push_back(AGHousehold(*it, this, idHouseholds));
            households.back().generatePeople(abs(numAdults[i]), numChilds[i], numAdults[i] < 0); //&statData
            //households.back().generateCars(statData.carRate);
            people -= households.back().getPeopleNbr();
            numAdults[i] = numAdults[numAdults.size() - idHouseholds];
            numChilds[i] = numChilds[numAdults.size() - idHouseholds];
        }
    }

    //people from outside of the city generation:
    generateIncomingPopulation();

    //TEST
    int nbrSingle = 0;
    int nbrCouple = 0;
    int nbrChild = 0;
    int nbrHH = 0;
    std::list<AGHousehold>::iterator itt;
    for (itt = households.begin(); itt != households.end(); ++itt) {
        if (itt->getAdultNbr() == 1) {
            nbrSingle++;
        }
        if (itt->getAdultNbr() == 2) {
            nbrCouple += 2;
        }
        nbrChild += itt->getPeopleNbr() - itt->getAdultNbr();
        nbrHH++;
    }
    //cout << "number hh: " << nbrHH << std::endl;
    //cout << "number single: " << nbrSingle << std::endl;
    //cout << "number couple: " << nbrCouple << std::endl;
    //cout << "number 3 or more: " << nbr3More << std::endl;
    //cout << "number adults: " << nbrSingle + nbrCouple + nbr3More << std::endl;
    //cout << "number children: " << nbrChild << std::endl;
    //cout << "number people: " << nbrSingle + nbrCouple + nbr3More + nbrChild << std::endl;
    //END TEST

    std::cout << "--> population:" << std::endl;
    std::cout << "  |-> city households: " << nbrHH << std::endl;
    std::cout << "  |-> city people: " << nbrSingle + nbrCouple + nbrChild << std::endl;
    std::cout << "    |-> city single: " << nbrSingle << " / (in) couple: " << nbrCouple << std::endl;
    std::cout << "    |-> city adults: " << nbrSingle + nbrCouple << std::endl;
    std::cout << "      |-> estimation: " << statData.getPeopleOlderThan(statData.limitAgeChildren) << std::endl;
    std::cout << "      |-> retired: " << statData.getPeopleOlderThan(statData.limitAgeRetirement) << std::endl;
    std::cout << "    |-> city children: " << nbrChild << std::endl;
    std::cout << "      |-> estimation: " << statData.getPeopleYoungerThan(statData.limitAgeChildren) << std::endl;

}

void
AGCity::generateIncomingPopulation() {
    for (int i = 0; i < statData.incomingTraffic; ++i) {
        AGAdult ad(statData.getRandomPopDistributed(statData.limitAgeChildren, statData.limitAgeRetirement));
        peopleIncoming.push_back(ad);
    }
}

void
AGCity::schoolAllocation() {
    std::list<AGHousehold>::iterator it;
    bool shortage;
    for (it = households.begin(); it != households.end(); ++it) {
        shortage = !it->allocateChildrenSchool();
        if (shortage) {
            /*ofstream fichier("test.txt", ios::app);  // ouverture en ecriture avec effacement du fichier ouvert
            if(fichier)
            {
              fichier << "===> WARNING: Not enough school places in the city for all children..." << std::endl;
              fichier.close();
            }
            else
              cerr << "Impossible d'ouvrir le fichier !" << std::endl;*/

            //std::cout << "===> WARNING: Not enough school places in the city for all children..." << std::endl;
        }
    }
}

void
AGCity::workAllocation() {
    const bool debug = OptionsCont::getOptions().getBool("debug");
    statData.AdultNbr = 0;
    //end tests
    /**
     * people from the city
     */
    std::list<AGHousehold>::iterator it;
    bool shortage;

    if (debug) {
        std::cout << "\n";
    }

    for (it = households.begin(); it != households.end(); ++it) {
        if (it->retiredHouseholders()) {
            continue;
        }
        shortage = !it->allocateAdultsWork();
        if (shortage) {
            std::cout << "===> ERROR: Not enough work positions in the city for all working people..." << std::endl;
        }
        statData.AdultNbr += it->getAdultNbr(); //TESTING
        if (debug) {
            std::cout << " processed " << statData.AdultNbr << " adults\r";
        }
    }

    /**
     * people from outside
     */
    bool allGatesReachAll = isPassengerNetworkStronglyConnected();
    if (allGatesReachAll) {
        for (const AGPosition& gate : cityGates) {
            if (!gate.getStreet().allows(SVC_PASSENGER)) {
                allGatesReachAll = false;
                break;
            }
        }
    }
    std::list<AGAdult>::iterator itA;
    for (itA = peopleIncoming.begin(); itA != peopleIncoming.end(); ++itA) {
        if (statData.workPositions > 0) {
            if (allGatesReachAll || cityGates.empty()) {
                itA->tryToWork(1, &workPositions);
            } else {
                itA->tryToWork(1, &workPositions, [this](const AGWorkPosition& wp) {
                    const AGPosition pos = wp.getPosition();
                    return hasReachableCityGate(pos, true) && hasReachableCityGate(pos, false);
                });
                if (!itA->isWorking()) {
                    itA->tryToWork(1, &workPositions, [this](const AGWorkPosition& wp) {
                        return hasReachableCityGate(wp.getPosition(), true);
                    });
                }
            }
        } else {
            //shouldn't happen
            std::cout << "not enough work for incoming people..." << std::endl;
        }
    }

    //BEGIN TESTS
    int workingP = 0;
    std::list<AGHousehold>::iterator itt;
    for (itt = households.begin(); itt != households.end(); ++itt) {
        if (itt->getAdultNbr() == 1) {
            if (itt->getAdults().front().isWorking()) {
                workingP++;
            }
        }
        if (itt->getAdultNbr() == 2) {
            if (itt->getAdults().front().isWorking()) {
                workingP++;
            }
            if (itt->getAdults().back().isWorking()) {
                workingP++;
            }
        }
    }
    std::cout << "  |-> working people: " << peopleIncoming.size() + workingP << std::endl;
    std::cout << "    |-> working people in city: " << workingP << std::endl;
    std::cout << "    |-> working people from outside: " << peopleIncoming.size() << std::endl;
    //END TESTS
}

void
AGCity::carAllocation() {
    statData.hhFarFromPT = 0;
    nbrCars = 0;
    std::list<AGHousehold>::iterator it;
    for (it = households.begin(); it != households.end(); ++it) {
        if (!it->isCloseFromPubTransport(&(statData.busStations))) {
            statData.hhFarFromPT++;
            nbrCars++;
            it->addACar();
        }
        statData.householdsNbr++;
    }
    // new rate: the rate on the people that have'nt any car yet:
    // nR = (R * Drivers - AlreadyCars) / (Drivers - AlreadyCars)
    double newRate = statData.carRate * statData.getPeopleOlderThan(statData.limitAgeChildren) - statData.hhFarFromPT;
    if (statData.getPeopleOlderThan(statData.limitAgeChildren) == statData.hhFarFromPT) {
        newRate = 0.;
    } else {
        newRate /= statData.getPeopleOlderThan(statData.limitAgeChildren) - statData.hhFarFromPT;
    }
    //std::cout << " - " << newRate << std::endl;
    if (newRate < 0 || newRate >= 1) {
        newRate = 0;
    }

    nbrCars = 0;
    //int nbrAdults = 0;
    for (it = households.begin(); it != households.end(); ++it) {
        it->generateCars(newRate);
        nbrCars += it->getCarNbr();
        //nbrAdults += it->getAdultNbr();
    }
    //TEST RESULTS
    //std::cout << "number of cars: " << nbrCars << std::endl;
    //std::cout << "number of adults: " << statData.getPeopleOlderThan(statData.limitAgeChildren) << std::endl;
    //std::cout << "real number of adults: " << nbrAdults << std::endl;
    //std::cout << "number of people far from public transport: " << statData.hhFarFromPT << std::endl;
    //std::cout << "original rate: " << setprecision(4) << statData.carRate << std::endl;
    //std::cout << "new rate: " << setprecision(4) << newRate << std::endl;
    //std::cout << "real rate: " << setprecision(4) << (double)nbrCars / (double)statData.getPeopleOlderThan(statData.limitAgeChildren) << std::endl;
    //END TEST RESULTS
}

const AGStreet&
AGCity::getStreet(const std::string& edge) {
    /**
     * verify if it is the first time this function is called
     * in this case, we have to complete the streets with the
     * network edges this means that streets are completely
     * loaded (no any more to be read from stat-file)
     */
    if (!streetsCompleted) {
        statData.consolidateStat();
        completeStreets();
        std::cout << "first completed in getStreet() of City: Consolidation of data not needed in ActivityGen any more" << std::endl;
    }
    //rest of the function
    std::vector<AGStreet*>::iterator it = streets.begin();
    while (it != streets.end()) {
        if ((*it)->getID() == edge) {
            return **it;
        }
        ++it;
    }
    std::cout << "===> ERROR: WRONG STREET EDGE (" << edge << ") given and not found in street set." << std::endl;
    throw ProcessError("Street not found with edge id " + edge);
}

const AGStreet&
AGCity::getRandomStreet() const {
    if (passengerStreets.empty()) {
        throw ProcessError(TL("No street that allows passenger vehicles found in this city."));
    }
    return *RandHelper::getRandomFrom(passengerStreets);
}


const AGCity::Connectivity&
AGCity::getConnectivity(SUMOVehicleClass vClass) const {
    Connectivity& conn = myConnectivity[vClass];
    if (conn.built) {
        return conn;
    }
    conn.built = true;
    const ROEdgeVector& edges = ROEdge::getAllEdges();
    const int n = (int)edges.size();
    std::vector<bool> allowed(n, false);
    for (int i = 0; i < n; ++i) {
        const ROEdge* const e = edges[i];
        if (e != nullptr && !e->isInternal() && (e->getPermissions() & vClass) == vClass) {
            allowed[i] = true;
        }
    }
    std::vector<std::vector<int> > adj(n);
    std::vector<std::vector<int> > undirAdj(n);
    conn.selfLoop.assign(n, false);
    for (int u = 0; u < n; ++u) {
        if (!allowed[u]) {
            continue;
        }
        for (const ROEdge* const succ : edges[u]->getSuccessors(vClass)) {
            if (succ == nullptr) {
                continue;
            }
            const int v = succ->getNumericalID();
            if (v < 0 || v >= n || !allowed[v]) {
                continue;
            }
            if (v == u) {
                conn.selfLoop[u] = true;
            } else {
                adj[u].push_back(v);
                undirAdj[u].push_back(v);
                undirAdj[v].push_back(u);
            }
        }
    }

    // Iterative Tarjan strongly connected components (reverse topological SCC IDs)
    conn.scc.assign(n, -1);
    conn.sccSize.clear();
    std::vector<int> disc(n, -1);
    std::vector<int> low(n, 0);
    std::vector<bool> onStack(n, false);
    std::vector<int> tarjanStack;
    std::vector<std::pair<int, int> > callStack;
    int timer = 0;
    for (int start = 0; start < n; ++start) {
        if (!allowed[start] || disc[start] != -1) {
            continue;
        }
        disc[start] = low[start] = timer++;
        tarjanStack.push_back(start);
        onStack[start] = true;
        callStack.push_back(std::make_pair(start, 0));
        while (!callStack.empty()) {
            const int u = callStack.back().first;
            int& idx = callStack.back().second;
            if (idx < (int)adj[u].size()) {
                const int v = adj[u][idx++];
                if (disc[v] == -1) {
                    disc[v] = low[v] = timer++;
                    tarjanStack.push_back(v);
                    onStack[v] = true;
                    callStack.push_back(std::make_pair(v, 0));
                } else if (onStack[v]) {
                    low[u] = MIN2(low[u], disc[v]);
                }
            } else {
                callStack.pop_back();
                if (!callStack.empty()) {
                    const int parent = callStack.back().first;
                    low[parent] = MIN2(low[parent], low[u]);
                }
                if (low[u] == disc[u]) {
                    const int sccId = (int)conn.sccSize.size();
                    int sz = 0;
                    while (true) {
                        const int w = tarjanStack.back();
                        tarjanStack.pop_back();
                        onStack[w] = false;
                        conn.scc[w] = sccId;
                        ++sz;
                        if (w == u) {
                            break;
                        }
                    }
                    conn.sccSize.push_back(sz);
                }
            }
        }
    }

    // Weakly connected components
    conn.wcc.assign(n, -1);
    int wccId = 0;
    std::vector<int> queue;
    for (int start = 0; start < n; ++start) {
        if (!allowed[start] || conn.wcc[start] != -1) {
            continue;
        }
        conn.wcc[start] = wccId;
        queue.clear();
        queue.push_back(start);
        for (int head = 0; head < (int)queue.size(); ++head) {
            const int u = queue[head];
            for (const int v : undirAdj[u]) {
                if (conn.wcc[v] == -1) {
                    conn.wcc[v] = wccId;
                    queue.push_back(v);
                }
            }
        }
        ++wccId;
    }

    // Condensation DAG between SCCs
    const int numScc = (int)conn.sccSize.size();
    conn.dagAdj.assign(numScc, std::vector<int>());
    for (int u = 0; u < n; ++u) {
        const int su = conn.scc[u];
        if (su < 0) {
            continue;
        }
        for (const int v : adj[u]) {
            const int sv = conn.scc[v];
            if (su != sv) {
                conn.dagAdj[su].push_back(sv);
            }
        }
    }
    for (int s = 0; s < numScc; ++s) {
        std::vector<int>& nbrs = conn.dagAdj[s];
        if (nbrs.size() > 1) {
            std::sort(nbrs.begin(), nbrs.end());
            nbrs.erase(std::unique(nbrs.begin(), nbrs.end()), nbrs.end());
        }
    }

    if (vClass == SVC_PASSENGER) {
        conn.sccPassengerStreets.assign(numScc, std::vector<const AGStreet*>());
        int commonScc = -2;
        bool allCanLoop = !passengerStreets.empty();
        for (const AGStreet* const s : passengerStreets) {
            const int id = s->getNumericalID();
            if (id >= 0 && id < n && conn.scc[id] >= 0) {
                const int sid = conn.scc[id];
                conn.sccPassengerStreets[sid].push_back(s);
                if (commonScc == -2) {
                    commonScc = sid;
                } else if (commonScc != sid) {
                    commonScc = -1;
                }
                if (conn.sccSize[sid] <= 1 && !conn.selfLoop[id]) {
                    allCanLoop = false;
                }
            } else {
                commonScc = -1;
                allCanLoop = false;
            }
        }
        conn.allPassengerStronglyConnected = (commonScc >= 0 && allCanLoop);
    }
    return conn;
}


bool
AGCity::isConnected(const AGStreet& from, const AGStreet& to, SUMOVehicleClass vClass) const {
    const Connectivity& conn = getConnectivity(vClass);
    const int u = from.getNumericalID();
    const int v = to.getNumericalID();
    if (u < 0 || v < 0 || u >= (int)conn.scc.size() || v >= (int)conn.scc.size()) {
        return false;
    }
    const int su = conn.scc[u];
    const int sv = conn.scc[v];
    if (su < 0 || sv < 0) {
        return false;
    }
    if (su == sv) {
        return true;
    }
    if (conn.wcc[u] != conn.wcc[v] || su < sv) {
        return false;
    }
    const std::pair<int, int> key(su, sv);
    const auto cached = conn.dagReachCache.find(key);
    if (cached != conn.dagReachCache.end()) {
        return cached->second;
    }
    std::vector<int> stack(1, su);
    std::set<int> visited;
    visited.insert(su);
    bool found = false;
    while (!stack.empty()) {
        const int cur = stack.back();
        stack.pop_back();
        for (const int nxt : conn.dagAdj[cur]) {
            if (nxt == sv) {
                found = true;
                break;
            }
            if (nxt > sv && visited.insert(nxt).second) {
                stack.push_back(nxt);
            }
        }
        if (found) {
            break;
        }
    }
    conn.dagReachCache[key] = found;
    return found;
}


bool
AGCity::canLoop(const AGStreet& street, SUMOVehicleClass vClass) const {
    const Connectivity& conn = getConnectivity(vClass);
    const int u = street.getNumericalID();
    if (u < 0 || u >= (int)conn.scc.size() || conn.scc[u] < 0) {
        return false;
    }
    return conn.sccSize[conn.scc[u]] > 1 || conn.selfLoop[u];
}


bool
AGCity::isConnected(const AGPosition& from, const AGPosition& to, SUMOVehicleClass vClass) const {
    if (&from.getStreet() == &to.getStreet()) {
        if (!isConnected(from.getStreet(), to.getStreet(), vClass)) {
            return false;
        }
        const double len = from.getStreet().getLength();
        if (MIN2(from.getPosition(), len) > MIN2(to.getPosition(), len)) {
            return canLoop(from.getStreet(), vClass);
        }
        return true;
    }
    return isConnected(from.getStreet(), to.getStreet(), vClass);
}


bool
AGCity::isRoundTripValid(const AGPosition& from, const AGPosition& to, SUMOVehicleClass vClass) const {
    return isConnected(from, to, vClass) && isConnected(to, from, vClass);
}


bool
AGCity::isEdgeSequenceValid(const AGPosition& dep, const std::list<AGPosition>& via,
                            const AGPosition& arr, SUMOVehicleClass vClass) const {
    if (via.empty()) {
        return isConnected(dep, arr, vClass);
    }
    const AGStreet* prev = &dep.getStreet();
    if (!isConnected(*prev, *prev, vClass)) {
        return false;
    }
    bool allSameStreet = true;
    for (const AGPosition& pos : via) {
        const AGStreet* const cur = &pos.getStreet();
        if (cur != prev) {
            allSameStreet = false;
            if (!isConnected(*prev, *cur, vClass)) {
                return false;
            }
            prev = cur;
        }
    }
    const AGStreet* const arrStreet = &arr.getStreet();
    if (arrStreet != prev) {
        allSameStreet = false;
        if (!isConnected(*prev, *arrStreet, vClass)) {
            return false;
        }
    }
    if (allSameStreet) {
        const double len = dep.getStreet().getLength();
        if (MIN2(dep.getPosition(), len) > MIN2(arr.getPosition(), len)) {
            return canLoop(dep.getStreet(), vClass);
        }
    }
    return true;
}


bool
AGCity::isPassengerNetworkStronglyConnected() const {
    return getConnectivity(SVC_PASSENGER).allPassengerStronglyConnected;
}


bool
AGCity::isCityGate(const AGPosition& pos) const {
    for (const AGPosition& gate : cityGates) {
        if (&gate.getStreet() == &pos.getStreet() && gate == pos) {
            return true;
        }
    }
    return false;
}


bool
AGCity::isCarReachable(const AGPosition& home, const AGPosition& dest) const {
    if (isRoundTripValid(home, dest, SVC_PASSENGER)) {
        return true;
    }
    return isCityGate(dest) && isConnected(home, dest, SVC_PASSENGER);
}


bool
AGCity::hasValidBusLines() const {
    if (!myValidBusLinesChecked) {
        myValidBusLinesChecked = true;
        myHasValidBusLines = false;
        for (const AGBusLine& bl : busLines) {
            if (!bl.buses.empty() && !bl.stations.empty()) {
                std::list<AGPosition> via;
                for (const AGPosition& pos : bl.stations) {
                    if (pos == bl.stations.front() || pos == bl.stations.back()) {
                        continue;
                    }
                    via.push_back(pos);
                }
                if (isEdgeSequenceValid(bl.stations.front(), via, bl.stations.back(), SVC_BUS)) {
                    myHasValidBusLines = true;
                    break;
                }
            }
            if (!bl.revBuses.empty() && !bl.revStations.empty()) {
                std::list<AGPosition> revVia;
                for (const AGPosition& pos : bl.revStations) {
                    if (pos == bl.revStations.front() || pos == bl.revStations.back()) {
                        continue;
                    }
                    revVia.push_back(pos);
                }
                if (isEdgeSequenceValid(bl.revStations.front(), revVia, bl.revStations.back(), SVC_BUS)) {
                    myHasValidBusLines = true;
                    break;
                }
            }
        }
    }
    return myHasValidBusLines;
}


const AGStreet*
AGCity::getRandomReachableStreet(const AGStreet& origin) const {
    if (passengerStreets.empty()) {
        throw ProcessError(TL("No street that allows passenger vehicles found in this city."));
    }
    const Connectivity& conn = getConnectivity(SVC_PASSENGER);
    if (conn.allPassengerStronglyConnected) {
        return &getRandomStreet();
    }
    const int id = origin.getNumericalID();
    if (id < 0 || id >= (int)conn.scc.size() || conn.scc[id] < 0) {
        return nullptr;
    }
    if (!canLoop(origin, SVC_PASSENGER)) {
        return nullptr;
    }
    const std::vector<const AGStreet*>& candidates = conn.sccPassengerStreets[conn.scc[id]];
    if (candidates.empty()) {
        return nullptr;
    }
    return RandHelper::getRandomFrom(candidates);
}


std::pair<AGPosition, AGPosition>
AGCity::getRandomConnectedPair() const {
    if (passengerStreets.empty()) {
        throw ProcessError(TL("No street that allows passenger vehicles found in this city."));
    }
    if (isPassengerNetworkStronglyConnected()) {
        AGPosition dep(getRandomStreet());
        AGPosition arr(getRandomStreet());
        return std::make_pair(dep, arr);
    }
    const int maxAttempts = 100;
    for (int attempt = 0; attempt < maxAttempts; ++attempt) {
        AGPosition candDep(*RandHelper::getRandomFrom(passengerStreets));
        AGPosition candArr(*RandHelper::getRandomFrom(passengerStreets));
        if (isConnected(candDep, candArr, SVC_PASSENGER)) {
            return std::make_pair(candDep, candArr);
        }
    }
    const AGStreet* const depStreet = RandHelper::getRandomFrom(passengerStreets);
    std::vector<const AGStreet*> reachable;
    for (const AGStreet* const s : passengerStreets) {
        if (isConnected(*depStreet, *s, SVC_PASSENGER)) {
            reachable.push_back(s);
        }
    }
    const AGStreet* const arrStreet = reachable.empty() ? depStreet : RandHelper::getRandomFrom(reachable);
    AGPosition dep(*depStreet);
    AGPosition arr(*arrStreet);
    if (depStreet == arrStreet && !canLoop(*depStreet, SVC_PASSENGER) && dep.getPosition() > arr.getPosition()) {
        std::swap(dep, arr);
    }
    return std::make_pair(dep, arr);
}


int
AGCity::getReachableCityGate(const AGPosition& target, bool incoming) const {
    const std::map<int, double>& weights = incoming ? statData.incoming : statData.outgoing;
    std::vector<int> weightedCandidates;
    double totalWeight = 0.0;
    bool hasAnyPositiveWeight = false;
    for (int i = 0; i < (int)cityGates.size(); ++i) {
        const auto wIt = weights.find(i);
        const double w = wIt != weights.end() ? wIt->second : 0.0;
        if (w > 0.0) {
            hasAnyPositiveWeight = true;
        }
        const bool ok = incoming ? isConnected(cityGates[i], target, SVC_PASSENGER) : isConnected(target, cityGates[i], SVC_PASSENGER);
        if (ok && w > 0.0) {
            weightedCandidates.push_back(i);
            totalWeight += w;
        }
    }
    if (!weightedCandidates.empty()) {
        if (weightedCandidates.size() == 1) {
            return weightedCandidates.front();
        }
        const double choice = RandHelper::rand(totalWeight);
        double cumul = 0.0;
        for (const int idx : weightedCandidates) {
            cumul += weights.find(idx)->second;
            if (choice < cumul) {
                return idx;
            }
        }
        return weightedCandidates.back();
    }
    if (!incoming || !hasAnyPositiveWeight) {
        std::vector<int> fallback;
        for (int i = 0; i < (int)cityGates.size(); ++i) {
            const bool ok = incoming ? isConnected(cityGates[i], target, SVC_PASSENGER) : isConnected(target, cityGates[i], SVC_PASSENGER);
            if (ok) {
                fallback.push_back(i);
            }
        }
        if (!fallback.empty()) {
            return fallback.size() == 1 ? fallback.front() : RandHelper::getRandomFrom(fallback);
        }
    }
    return -1;
}


bool
AGCity::hasReachableCityGate(const AGPosition& target, bool incoming) const {
    const std::map<int, double>& weights = incoming ? statData.incoming : statData.outgoing;
    bool hasAnyPositiveWeight = false;
    for (int i = 0; i < (int)cityGates.size(); ++i) {
        const auto wIt = weights.find(i);
        const double w = wIt != weights.end() ? wIt->second : 0.0;
        if (w > 0.0) {
            hasAnyPositiveWeight = true;
        }
        const bool ok = incoming ? isConnected(cityGates[i], target, SVC_PASSENGER) : isConnected(target, cityGates[i], SVC_PASSENGER);
        if (ok && w > 0.0) {
            return true;
        }
    }
    if (!incoming || !hasAnyPositiveWeight) {
        for (int i = 0; i < (int)cityGates.size(); ++i) {
            const bool ok = incoming ? isConnected(cityGates[i], target, SVC_PASSENGER) : isConnected(target, cityGates[i], SVC_PASSENGER);
            if (ok) {
                return true;
            }
        }
    }
    return false;
}


/****************************************************************************/
